<div class='content-wrapper transparent' id='home'>
    <div class='messages'></div>
    <header class='home-hero'>
        <h1><img class='home-logo' src='img/logo.png' width='1120' height='421' alt='<%- ctx.name %>'/></h1>
        <% if (ctx.canListPosts) { %>
            <form class='home-search'>
                <label for='home-search-text'>Search the collection by tag</label>
                <div class='home-search-row'>
                    <%= ctx.makeTextInput({id: 'home-search-text', name: 'search-text', placeholder: 'e.g. blue_hair cat_ears'}) %>
                    <input type='submit' value='Search'/>
                </div>
            </form>
            <p class='home-links'>
                <a href='<%- ctx.formatClientLink('posts') %>'>Browse all posts</a>
                <a href='<%- ctx.formatClientLink('help', 'search', 'posts') %>'>Search syntax help</a>
            </p>
        <% } %>
    </header>
    <div class='home-columns'>
        <div class='post-info-container'></div>
        <div class='home-side'>
            <div class='stats-container'></div>
            <% if (ctx.canUploadPosts || ctx.canListTags || ctx.canListPools || ctx.canListComments) { %>
                <nav class='home-quick-links' aria-label='Quick links'>
                    <ul>
                        <% if (ctx.canUploadPosts) { %><li><a href='<%- ctx.formatClientLink('upload') %>'>Upload something new</a></li><% } %>
                        <% if (ctx.canListTags) { %><li><a href='<%- ctx.formatClientLink('tags') %>'>Browse tags</a></li><% } %>
                        <% if (ctx.canListPools) { %><li><a href='<%- ctx.formatClientLink('pools') %>'>Browse pools</a></li><% } %>
                        <% if (ctx.canListComments) { %><li><a href='<%- ctx.formatClientLink('comments') %>'>Latest comments</a></li><% } %>
                    </ul>
                </nav>
            <% } %>
        </div>
    </div>
    <% if (ctx.canListPosts) { %>
        <section class='home-recent' aria-labelledby='home-recent-heading'>
            <div class='home-section-header'>
                <h2 id='home-recent-heading'>Recently uploaded</h2>
                <a href='<%- ctx.formatClientLink('posts') %>'>See all posts</a>
            </div>
            <div class='recent-posts-container'></div>
        </section>
    <% } %>
    <footer class='footer-container'></footer>
</div>
