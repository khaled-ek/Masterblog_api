/**
 * Registers the Enter-key listener on the search input once the DOM is ready.
 */
document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.getElementById("search-query");
    if (searchInput) {
        searchInput.addEventListener("keydown", function (event) {
            if (event.key === "Enter") {
                searchPosts();
            }
        });
    }
});

/**
 * Restores a saved API base URL from localStorage on load and fetches posts.
 */
window.onload = function() {
    // Attempt to retrieve the API base URL from the local storage
    var savedBaseUrl = localStorage.getItem('apiBaseUrl');
    // If a base URL is found in local storage, load the posts
    if (savedBaseUrl) {
        document.getElementById('api-base-url').value = savedBaseUrl;
        loadPosts();
    }
}

/**
 * Fetches all blog posts from the API and renders them into #post-container.
 *
 * Persists the current #api-base-url input value to localStorage under
 * `apiBaseUrl` and sends a `GET` request to `${baseUrl}/posts`.
 */
function loadPosts() {
    // Retrieve the base URL from the input field and save it to local storage
    var baseUrl = document.getElementById('api-base-url').value;
    localStorage.setItem('apiBaseUrl', baseUrl);

    // Use the Fetch API to send a GET request to the /posts endpoint
    fetch(baseUrl + '/posts')
        .then(response => response.json())  // Parse the JSON data from the response
        .then(data => {  // Once the data is ready, we can use it
            // Clear out the post container first
            const postContainer = document.getElementById('post-container');
            postContainer.innerHTML = '';

            // For each post in the response, create a new post element and add it to the page
            data.forEach(post => {
                const postDiv = document.createElement('div');
                postDiv.className = 'post';
                postDiv.innerHTML = `<h2>${post.title}</h2><p>${post.author}</p><p>${post.date}</p><p>${post.content}</p>
                <button onclick="deletePost(${post.id})">Delete</button>`;
                postContainer.appendChild(postDiv);
            });
        })
        .catch(error => console.error('Error:', error));  // If an error occurs, log it to the console
}

/**
 * Reads form inputs, formats today's local date as YYYY-MM-DD, and creates a post.
 *
 * Sends a `POST` request with JSON payload to `${baseUrl}/posts` and calls
 * `loadPosts()` after the response resolves.
 */
function addPost() {
    // Retrieve the values from the input fields
    var baseUrl = document.getElementById('api-base-url').value;
    var postTitle = document.getElementById('post-title');
    var postContent = document.getElementById('post-content');
    var postAuthor = document.getElementById('post-author');
    /*var postDate = new Intl.DateTimeFormat("en-CA", {
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
        }).format(new Date());*/

    const now = new Date();
    const postDate = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),].join("-");

    const body = JSON.stringify({
        title: postTitle.value,
        author: postAuthor.value,
        date: postDate,
        content: postContent.value,
    });

    console.log("postDate:", postDate, "body:", body);

    // Use the Fetch API to send a POST request to the /posts endpoint
    fetch(baseUrl + '/posts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: postTitle.value, author: postAuthor.value, date: postDate, content: postContent.value })
    })
    .then(response => response.json())  // Parse the JSON data from the response
    .then(post => {
        console.log('Post added:', post);
        postTitle.value = '';
        postContent.value = '';
        postAuthor.value = '';
        loadPosts(); // Reload the posts after adding a new one
    })
    .catch(error => console.error('Error:', error));  // If an error occurs, log it to the console
}

/**
 * Sends a DELETE request for a single post and refreshes the displayed list.
 *
 * @param {number|string} postId - Identifier of the post to remove.
 */
function deletePost(postId) {
    var baseUrl = document.getElementById('api-base-url').value;

    // Use the Fetch API to send a DELETE request to the specific post's endpoint
    fetch(baseUrl + '/posts/' + postId, {
        method: 'DELETE'
    })
    .then(response => {
        console.log('Post deleted:', postId);
        loadPosts(); // Reload the posts after deleting one
    })
    .catch(error => console.error('Error:', error));  // If an error occurs, log it to the console
}

function normalizeBaseUrl(rawUrl) {
    return (rawUrl || "").trim().replace(/\/+$/, "");
}

/**
 * Renders a list of posts or a fallback message into #post-container.
 *
 * @param {Array<Object>} posts - Post objects to display.
 * @param {string} [emptyMessage="No posts found."] - Message shown when `posts` is empty or not an array.
 */
function renderPosts(posts, emptyMessage = "No posts found.") {
    const postContainer = document.getElementById("post-container");
    postContainer.innerHTML = "";

    if (!Array.isArray(posts) || posts.length === 0) {
        postContainer.innerHTML = `<p>${emptyMessage}</p>`;
        return;
    }

    posts.forEach(post => {
        const postDiv = document.createElement("div");
        postDiv.className = "post";
        postDiv.innerHTML = `
            <h2>${post.title}</h2>
            <p>${post.author}</p>
            <p>${post.date}</p>
            <p>${post.content}</p>
            <button onclick="deletePost(${post.id})">Delete</button>
        `;
        postContainer.appendChild(postDiv);
    });
}


/**
 * Searches posts using #search-query and renders matching results.
 *
 * Falls back to `loadPosts()` when the trimmed search query is empty; otherwise
 * requests `GET ${baseUrl}/posts/search?search=...` with URI encoding.
 */
function searchPosts() {
    const baseUrl = normalizeBaseUrl(document.getElementById("api-base-url").value);
    const searchInput = document.getElementById("search-query");
    const query = (searchInput ? searchInput.value : "").trim();

    if (!query) {
        loadPosts();
        return;
    }

    fetch(`${baseUrl}/posts/search?search=${encodeURIComponent(query)}`)
        .then(response => response.json())
        .then(data => {
            renderPosts(data, `No posts matching "${query}".`);
        })
        .catch(error => console.error("Error:", error));
}

// Function to reset the search box and reload all posts
function clearSearch() {
    const searchInput = document.getElementById("search-query");
    if (searchInput) {
        searchInput.value = "";
    }
    loadPosts();
}
