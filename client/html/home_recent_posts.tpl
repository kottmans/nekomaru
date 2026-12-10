<% if (ctx.posts.length) { %>
    <ul class='home-recent-grid'>
        <% for (let post of ctx.posts) { %>
            <li>
                <a href='<%- ctx.formatClientLink('post', post.id) %>'>
                    <img src='<%- post.thumbnailUrl %>' alt='Post #<%- post.id %>' loading='lazy'/>
                </a>
            </li>
        <% } %>
    </ul>
<% } else { %>
    <p class='home-recent-empty'>No posts yet.</p>
<% } %>
