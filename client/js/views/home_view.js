"use strict";

const router = require("../router.js");
const api = require("../api.js");
const uri = require("../util/uri.js");
const misc = require("../util/misc.js");
const views = require("../util/views.js");
const featuredArtwork = require("../util/featured_artwork.js");
const PostContentControl = require("../controls/post_content_control.js");
const PostNotesOverlayControl = require("../controls/post_notes_overlay_control.js");
const TagAutoCompleteControl = require("../controls/tag_auto_complete_control.js");

const template = views.getTemplate("home");
const footerTemplate = views.getTemplate("home-footer");
const statsTemplate = views.getTemplate("home-stats");
const featuredPostTemplate = views.getTemplate("home-featured-post");
const recentPostsTemplate = views.getTemplate("home-recent-posts");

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
        // without a descriptive tag is not shown (WEB_SPEC §6).
        if (
            postInfo.featuredPost &&
            !featuredArtwork.isDescribed(postInfo.featuredPost)
        ) {
            postInfo = Object.assign({}, postInfo, { featuredPost: null });
        }
        // A featured image opens its post (WEB_SPEC §6), for anyone the post
        // page admits: the server checks posts:view itself, which a viewer
        // of the featured post alone (posts:view:featured) may not hold.
        // Video and Flash keep their playback controls instead.
        const postUrl =
            postInfo.featuredPost && api.hasExactPrivilege("posts:view")
                ? uri.formatClientLink("post", postInfo.featuredPost.id)
                : null;
        const linked =
            !!postUrl &&
            ["image", "animation"].includes(postInfo.featuredPost.type);
        views.replaceContent(
            this._postInfoContainerNode,
            featuredPostTemplate(
                Object.assign({}, postInfo, {
                    featuredPostUrl: linked ? postUrl : null,
                    captionPostUrl: postUrl,
                })
            )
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
                    // The artwork keeps its own shape (WEB_SPEC §6): at
                    // most as wide as the card and no taller than two
                    // thirds of the window, so a tall image is centred,
                    // not letterboxed.
                    return [
                        postContainerNode.clientWidth,
                        Math.floor((window.innerHeight * 2) / 3),
                    ];
                },
                "fit-both",
                featuredArtwork.altText(postInfo.featuredPost)
            );

            // Notes can hold links of their own, which may not sit inside
            // the post's link: a linked image shows its notes on its post.
            if (!linked) {
                this._postNotesOverlay = new PostNotesOverlayControl(
                    postContainerNode.querySelector(".post-overlay"),
                    postInfo.featuredPost
                );
            }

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
