# Blog Posts Full-Stack App

A full-stack blog post manager built with Flask and vanilla JavaScript. The back-end exposes a JSON REST API backed by atomic JSON file storage, while the front-end serves `index.html` with custom styling and client-side JavaScript.

## Features

- **Create posts** (`POST /api/posts`) with field validation, date parsing, auto-incremented IDs, and atomic JSON persistence.
- **List and sort posts** (`GET /api/posts`) with optional case-insensitive `sort` and `direction` query parameters.
- **Search posts** (`GET /api/posts/search`) using a case-insensitive substring match across `title`, `content`, `author`, and `date`.
- **Update posts** (`PUT /api/posts/<int:id>`) supporting partial updates and validation.
- **Delete posts** (`DELETE /api/posts/<int:id>`) by post ID.
- **Interactive web UI** (`GET /`) to configure the API base URL (saved in `localStorage`), add posts, search or clear results, and delete posts.

## Project Structure

```text
project-root/
├── backend/
│   ├── static/
│   │   └── masterblog.json # Sample/master blog data file
│   ├── backend_app.py      # Flask API routes and storage/helper logic
│   └── posts.json          # Active JSON storage file (POSTS_FILE)
├── frontend/
│   ├── static/
│   │   ├── main.js         # Front-end DOM & Fetch API logic
│   │   └── styles.css      # Front-end stylesheet
│   ├── templates/
│   │   └── index.html      # Main HTML template
│   └── frontend_app.py     # Flask app serving the UI on port 5001
└── README.md