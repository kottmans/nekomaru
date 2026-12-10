<dl class='home-stats'>
    <div class='home-stat'>
        <dt>Posts in the collection</dt>
        <dd><%- ctx.postCount %></dd>
    </div>
    <% if (!!ctx.diskUsage) { %>
        <div class='home-stat'>
            <dt>Media stored</dt>
            <dd><%= ctx.makeFileSize(ctx.diskUsage) %></dd>
        </div>
    <% } %>
</dl>
