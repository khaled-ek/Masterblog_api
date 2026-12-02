from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_swagger_ui import get_swaggerui_blueprint

from datetime import datetime

import os
import json
import threading
import tempfile

app = Flask(__name__)
CORS(app)  # This will enable CORS for all routes

SWAGGER_URL="/api/docs"  # (1) swagger endpoint e.g. HTTP://localhost:5002/api/docs
API_URL="/static/masterblog.json" # (2) ensure you create this dir and file

swagger_ui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={
        'app_name': 'Masterblog API' # (3) You can change this if you like
    }
)
app.register_blueprint(swagger_ui_blueprint, url_prefix=SWAGGER_URL)

POSTS_FILE = "posts.json"

STORAGE_LOCK = threading.Lock()


def _fetch_post_by_id(post_id, blog_posts):
    """Find a blog post by ID and return (index, post), or None if not found."""
    target_id = str(post_id)
    for index, post in enumerate(blog_posts):
        if isinstance(post, dict) and str(post.get("id")) == target_id:
            return index, post
    return None


def _read_posts_from_file(file_name):
    """Retrieve a list of blog posts from a JSON file safely."""
    with STORAGE_LOCK:
        try:
            with open(file_name, "r", encoding="utf-8") as file:
                data = json.load(file)
                if isinstance(data, list):
                    return data
                print(f"Warning: Expected a JSON list in '{file_name}', got {type(data).__name__}.")
                return []
        except FileNotFoundError:
            return []
        except json.JSONDecodeError:
            print(f"Error: The file '{file_name}' contains invalid or empty JSON.")
            return []
        except OSError as error:
            print(f"Error reading file '{file_name}': {error}")
            return []


def _save_posts_to_file(blog_posts, file_name):
    """Atomically store blog posts in a JSON file.

        Creates parent directories if they do not exist, acquires ``STORAGE_LOCK``
        for thread safety, writes formatted UTF-8 JSON to a temporary file in the
        target directory

        Args:
            blog_posts: JSON-serializable collection or structure of blog posts to
            write to disk.
            file_name: Destination path for the JSON file.

        Raises:
        Exception: Re-raises any exception raised during serialization or file
            operations after attempting temporary-file cleanup.
    """
    directory = os.path.dirname(os.path.abspath(file_name))
    os.makedirs(directory, exist_ok=True)

    with STORAGE_LOCK:
        fd, temp_path = tempfile.mkstemp(dir=directory, prefix=".posts_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as temp_file:
                json.dump(blog_posts, temp_file, indent=4, ensure_ascii=False)
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_path, file_name)
        except Exception:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise


def _parse_date(raw_date):
    """Validate YYYY-MM-DD date string; return (date_str, error_msg)."""
    if raw_date is None or str(raw_date).strip() == "":
        return None, "Date is required (expected YYYY-MM-DD)."
    date_str = str(raw_date).strip()
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return date_str, None
    except ValueError:
        return None, "Date must be in YYYY-MM-DD format."


def _parse_sort_date(raw_date):
    """Convert 'YYYY-MM-DD' string to a date object for accurate sorting."""
    if raw_date:
        try:
            return datetime.strptime(str(raw_date).strip(), "%Y-%m-%d").date()
        except ValueError:
            pass
    # Fallback for missing/malformed dates so sorting never crashes
    return datetime.min.date()


def _sort_key(post, field):
    value = post.get(field)
    if field == "date":
        return _parse_sort_date(value)
    return str(value or "").lower()




@app.route("/api/posts", methods=["GET"])
def get_posts():
    """Retrieve blog posts, optionally sorted by a supported field.

        Reads posts from ``POSTS_FILE`` via ``_read_posts_from_file``. When
        neither ``sort`` nor ``direction`` is passed in the query string, returns
        all posts unsorted. When sorting is requested, both query parameters must
        be supplied and valid (case-insensitive, surrounding whitespace stripped).

        Query Parameters:
            sort: Field to sort by. Must be one of ``title``, ``content``,
                ``author``, or ``date``.
            direction: Sort order. Must be ``asc`` or ``desc``.

        Returns:
            tuple[Response, int]: A JSON response body and HTTP status code:
                - ``200``: JSON list of blog post objects (unsorted or sorted).
                - ``400``: JSON ``{"error": ...}`` object if a sort parameter is
                  missing or has an invalid value.
    """

    posts = _read_posts_from_file(POSTS_FILE)

    sort = (request.args.get("sort") or "").strip().lower()
    direction = (request.args.get("direction") or "").strip().lower()

    # No sort query params provided: return all posts with full fields
    if not sort and not direction:
        return jsonify(posts), 200

    if not sort:
        return jsonify({"error": "Sort must be provided."}), 400
    if not direction:
        return jsonify({"error": "Direction must be provided."}), 400

    valid_sort_fields = ["title", "content", "author", "date"]
    valid_directions = ["asc", "desc"]

    if sort not in valid_sort_fields:
        return jsonify({
            "error": "Sort must be one of: title, content, author, or date."
        }), 400

    if direction not in valid_directions:
        return jsonify({
            "error": "Direction must be either 'asc' or 'desc'."
        }), 400

    reverse = direction == "desc"
    sorted_posts = sorted(posts, key=lambda post: _sort_key(post, sort), reverse=reverse)

    return jsonify(sorted_posts), 200




@app.route('/api/posts', methods=['POST'])
def add_post():
    """Create a new blog post and persist it to storage.

        Parses the incoming JSON request body, validates ``title``, ``content``,
        and ``author`` as non-empty strings after stripping whitespace, and
        validates ``date`` via ``_parse_date``. Assigns an auto-incremented
        integer ``id`` one higher than the current maximum (or ``1`` when no
        posts exist), appends the post, and writes all posts to ``POSTS_FILE``
        via ``_save_posts_to_file``.

        JSON Body Fields:
            title: Post title. Required; whitespace-only values are rejected.
            content: Post body text. Required; whitespace-only values are rejected.
            author: Post author name. Required; whitespace-only values are rejected.
            date: Optional or raw date input passed to ``_parse_date``.

        Returns:
            tuple[Response, int]: A JSON response body and HTTP status code:
                - ``201``: JSON representation of the newly created post including
                  its generated ``id``.
                - ``400``: JSON object containing a combined ``error`` string and
                  an ``errors`` list when validation fails or the payload is
                  invalid/missing JSON.
        """

    posts = _read_posts_from_file(POSTS_FILE)

    data = request.get_json(silent=True) or {}

    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    author = (data.get("author") or "").strip()
    raw_date = data.get("date")

    errors = []
    if not title:
        errors.append("Title is required.")
    if not content:
        errors.append("Content is required.")
    if not author:
        errors.append("Author is required.")

    date_str, date_error = _parse_date(raw_date)
    if date_error:
        errors.append(date_error)
    print(raw_date)
    if errors:
        return jsonify({"error": " ".join(errors), "errors": errors}), 400

    new_id = max((post["id"] for post in posts), default=0) + 1

    new_post = {"id": new_id, "author": author, "title": title, "content": content, "date": date_str}

    posts.append(new_post)

    _save_posts_to_file(posts, POSTS_FILE)

    return jsonify(new_post), 201


@app.route("/api/posts/<int:id>", methods=["DELETE"])
def delete_post(id):
    """Delete a blog post by its ID and persist the updated list.

        Loads posts from ``POSTS_FILE`` via ``_read_posts_from_file``, locates
        the post matching ``id`` using ``_fetch_post_by_id``, removes it from the
        list, and saves the remaining posts via ``_save_posts_to_file``.

        Args:
            id: Unique integer identifier of the post to delete.

        Returns:
            tuple[Response, int] | Response: A JSON response (and status code):
                - ``200``: JSON ``{"success": ...}`` confirmation message when
                  deleted (Flask defaults to status ``200`` when omitted).
                - ``404``: JSON ``{"error": "Post not found."}`` object if no post
                  with ``id`` exists.
        """
    posts = _read_posts_from_file(POSTS_FILE)
    match = _fetch_post_by_id(id, posts)
    if match is None:
        return jsonify({"error": "Post not found."}), 404

    index, _ = match
    posts.pop(index)
    _save_posts_to_file(posts, POSTS_FILE)

    return jsonify({"success": f"Post with id {id} has been deleted successfully."})

@app.route('/api/posts/<int:id>', methods=['PUT'])
def update_post(id):
    """Update an existing blog post by its ID and persist changes.

        Reads posts from ``POSTS_FILE`` via ``_read_posts_from_file`` and looks
        up the post matching ``id``. If present, applies any provided fields from
        the JSON body (``title``, ``content``, ``author``, and non-``None``
        ``date``) after validation, saves all posts via ``_save_posts_to_file``,
        and returns the updated post.

        Args:
            id: Unique integer identifier of the post to update.

        JSON Body Fields:
            title: Optional updated title. If provided, must not be empty or
                whitespace-only.
            content: Optional updated body text. If provided, must not be empty or
                whitespace-only.
            author: Optional updated author name. If provided, must not be empty or
                whitespace-only.
            date: Optional updated date validated via ``_parse_date`` when
                provided and not ``None``.

        Returns:
            tuple[Response, int]: A JSON response body and HTTP status code:
                - ``200``: JSON representation of the updated blog post.
                - ``400``: JSON object with a combined ``error`` string and an
                  ``errors`` list when field validation fails.
                - ``404``: JSON ``{"error": "Post not found."}`` object if no post
                  with ``id`` exists.
        """

    posts = _read_posts_from_file(POSTS_FILE)

    indx = next(
        (i for i, item in enumerate(posts) if item.get("id") == id),
        None,
    )
    if indx is None:
        return jsonify({"error": "Post not found."}), 404

    data = request.get_json(silent=True) or {}
    errors = []

    if "title" in data:
        title = (data.get("title") or "").strip()
        if not title:
            errors.append("Title cannot be empty.")
        else:
            posts[indx]["title"] = title

    if "content" in data:
        content = (data.get("content") or "").strip()
        if not content:
            errors.append("Content cannot be empty.")
        else:
            posts[indx]["content"] = content

    if "author" in data:
        author = (data.get("author") or "").strip()
        if not author:
            errors.append("Author cannot be empty.")
        else:
            posts[indx]["author"] = author

    if "date" in data and data.get("date") is not None:
        date_str, date_error = _parse_date(data.get("date"))
        if date_error:
            errors.append(date_error)
        else:
            posts[indx]["date"] = date_str

    if errors:
        return jsonify({"error": " ".join(errors), "errors": errors}), 400

    _save_posts_to_file(posts, POSTS_FILE)

    return jsonify(posts[indx]), 200

@app.route("/api/posts/search", methods=["GET"])
def search_post():
    """Search blog posts by a case-insensitive substring across post fields.

        Reads posts from ``POSTS_FILE`` via ``_read_posts_from_file`` and looks
        for ``search`` in the query string (stripped and lowercased). When no
        non-empty query is provided, returns an empty list rather than matching
        all posts. Otherwise returns every post where the query appears as a
        substring of ``title``, ``content``, ``author``, or ``date``.

        Query Parameters:
            search: Substring to match against each post's ``title``,
                ``content``, ``author``, and ``date`` values. Empty or
                whitespace-only values yield an empty result list.

        Returns:
            tuple[Response, int]: A JSON list of matching blog post objects with
                HTTP status ``200`` (or an empty JSON list ``[]`` if ``search``
                is blank or there are no matches).
        """

    posts = _read_posts_from_file(POSTS_FILE)

    query = (request.args.get("search") or "").strip().lower()

    if not query:
        return jsonify([]), 200

    fields = ("title", "content", "author", "date")
    found_posts = [
        post for post in posts
        if any(query in str(post.get(field) or "").lower() for field in fields)
    ]

    return jsonify(found_posts), 200


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5002, debug=True)
