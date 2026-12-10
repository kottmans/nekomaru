<ul>
    <li>Nekomaru, based on <a href='https://github.com/rr-/szurubooru'>szurubooru</a></li><span class='sep'>
    </span><li>Build <a class='version' href='https://github.com/kottmans/nekomaru/commits/main'><%- ctx.version %></a><%- ctx.isDevelopmentMode ? " (DEV MODE)" : "" %> from <%= ctx.makeRelativeTime(ctx.buildDate) %></li><span class='sep'>
    </span><% if (ctx.canListSnapshots) { %><li><a href='<%- ctx.formatClientLink('history') %>'>History</a></li><span class='sep'>
    </span><% } %>
</ul>
