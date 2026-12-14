<% if (ctx.featuredPost) { %>
    <section class='home-featured' aria-labelledby='home-featured-heading'>
        <h2 id='home-featured-heading'>Featured post</h2>
        <% if (ctx.featuredPostUrl) { %>
            <a class='post-container home-featured-link' href='<%- ctx.featuredPostUrl %>'></a>
        <% } else { %>
            <div class='post-container'></div>
        <% } %>
        <p class='home-featured-caption'>
            Featured<% if (ctx.featuringTime) { %> <%= ctx.makeRelativeTime(ctx.featuringTime) %><% } %>
            by <%= ctx.makeUserLink(ctx.featuringUser) %> ·
            <% if (ctx.captionPostUrl) { %><a href='<%- ctx.captionPostUrl %>'>@<%- ctx.featuredPost.id %></a><% } else { %>@<%- ctx.featuredPost.id %><% } %>
        </p>
    </section>
<% } %>
