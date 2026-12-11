"use strict";

const router = require("../router.js");
const uri = require("../util/uri.js");
const misc = require("../util/misc.js");
const views = require("../util/views.js");
const PostContentControl = require("../controls/post_content_control.js");
const PostNotesOverlayControl = require("../controls/post_notes_overlay_control.js");
const TagAutoCompleteControl = require("../controls/tag_auto_complete_control.js");

const template = views.getTemplate("home");
const footerTemplate = views.getTemplate("home-footer");
const statsTemplate = views.getTemplate("home-stats");
const featuredPostTemplate = views.getTemplate("home-featured-post");
const recentPostsTemplate = views.getTemplate("home-recent-posts");

const FEATURED_ALT_TAG_COUNT = 20;

// The featured artwork's text alternative: the post and its tags, which the
// viewer can already read on the post's own page. Underscores are read as
// spaces; a long tag list is cut short. Only tagged posts are shown.
function featuredAltText(post) {
    const tagNames = post.tagNames.map((name) => name.replace(/_/g, " "));
    const shown = tagNames.slice(0, FEATURED_ALT_TAG_COUNT).join(", ");
    const more = tagNames.length - FEATURED_ALT_TAG_COUNT;
    return (
        `Post #${post.id}, tagged ${shown}` +
        (more > 0 ? `, and ${more} more` : "")
    );
}

class HomeView {
    constructor(ctx) {
        this._hostNode = document.getElementById("content-holder");
        this._ctx = ctx;

        const sourceNode = template(ctx);
        views.replaceContent(this._hostNode, sourceNode);
        views.syncScrollPosition();

        if (this._formNode) {
            this._autoCompleteControl = new TagAutoCompleteControl(
                this._searchInputNode,
                {
                    confirm: (tag) =>
                        this._autoCompleteControl.replaceSelectedText(
                            misc.escapeSearchTerm(tag.matchingNames[0]),
                            true
                        ),
                    isNegationAllowed: true,
                }
            );
            this._formNode.addEventListener("submit", (e) =>
                this._evtFormSubmit(e)
            );
        }
    }

    showSuccess(text) {
        views.showSuccess(this._hostNode, text);
    }

    showError(text) {
        views.showError(this._hostNode, text);
    }

    setStats(stats) {
        views.replaceContent(
            this._statsContainerNode,
            statsTemplate(Object.assign({}, stats))
        );
        views.replaceContent(
            this._footerContainerNode,
            footerTemplate(Object.assign({}, this._ctx))
        );
    }

    setRecentPosts(posts) {
        if (this._recentPostsContainerNode) {
            views.replaceContent(
                this._recentPostsContainerNode,
                recentPostsTemplate({ posts: [...posts] })
            );
        }
    }

    setRecentPostsUnavailable() {
        if (this._recentPostsContainerNode) {
            views.replaceContent(
                this._recentPostsContainerNode,
                views.htmlToDom(
                    "<p class='home-recent-empty'>Recent uploads could not be loaded.</p>"
                )
            );
        }
    }

    setFeaturedPost(postInfo) {
        // Featured artwork is described by its tags, so a featured post
        // without tags is not shown (WEB_SPEC §6).
        if (postInfo.featuredPost && !postInfo.featuredPost.tags.length) {
            postInfo = Object.assign({}, postInfo, { featuredPost: null });
        }
        views.replaceContent(
            this._postInfoContainerNode,
            featuredPostTemplate(postInfo)
        );
        const postContainerNode = this._postContainerNode;
        if (postContainerNode && postInfo.featuredPost) {
            // The size callback keeps its own node: after the view is left
            // the live lookup would find nothing (and the control's
            // removal watcher unsubscribes it).
            this._postContentControl = new PostContentControl(
                postContainerNode,
                postInfo.featuredPost,
                () => {
                    const width = postContainerNode.clientWidth;
                    return [width, Math.max(width * 0.75, 200)];
                },
                "fit-both",
                featuredAltText(postInfo.featuredPost)
            );

            this._postNotesOverlay = new PostNotesOverlayControl(
                postContainerNode.querySelector(".post-overlay"),
                postInfo.featuredPost
            );

            if (
                postInfo.featuredPost.type === "video" ||
                postInfo.featuredPost.type === "flash"
            ) {
                this._postContentControl.disableOverlay();
            }
        }
    }

    get _footerContainerNode() {
        return this._hostNode.querySelector(".footer-container");
    }

    get _statsContainerNode() {
        return this._hostNode.querySelector(".stats-container");
    }

    get _recentPostsContainerNode() {
        return this._hostNode.querySelector(".recent-posts-container");
    }

    get _postInfoContainerNode() {
        return this._hostNode.querySelector(".post-info-container");
    }

    get _postContainerNode() {
        return this._hostNode.querySelector(".post-container");
    }

    get _formNode() {
        return this._hostNode.querySelector("form");
    }

    get _searchInputNode() {
        return this._formNode.querySelector("input[name=search-text]");
    }

    _evtFormSubmit(e) {
        e.preventDefault();
        this._searchInputNode.blur();
        router.show(
            uri.formatClientLink("posts", {
                query: this._searchInputNode.value,
            })
        );
    }
}

module.exports = HomeView;
