"use strict";

// Featured artwork is described by its tags (docs/WEB_SPEC.md §6). A tag
// describes it only if it leaves visible text once underscores are read as
// spaces: "___" or a name of invisible characters does not.

const ALT_TAG_COUNT = 20;

// Whitespace, control and format characters, and combining marks: nothing
// a reader would see on its own. A RegExp object, so the build's transpiler
// leaves the Unicode property escapes alone.
const INVISIBLE = new RegExp("[\\s\\p{C}\\p{M}]", "gu");

function _readable(name) {
    return name.replace(/_/g, " ").replace(/\s+/g, " ").trim();
}

function descriptiveTagNames(post) {
    return post.tagNames
        .map(_readable)
        .filter((name) => name.replace(INVISIBLE, "").length > 0);
}

function isDescribed(post) {
    return descriptiveTagNames(post).length > 0;
}

// "Post #<id>, tagged <tags>", at most ALT_TAG_COUNT of them. Only for a
// post that isDescribed.
function altText(post) {
    const names = descriptiveTagNames(post);
    const shown = names.slice(0, ALT_TAG_COUNT).join(", ");
    const more = names.length - ALT_TAG_COUNT;
    return (
        `Post #${post.id}, tagged ${shown}` +
        (more > 0 ? `, and ${more} more` : "")
    );
}

module.exports = {
    isDescribed: isDescribed,
    altText: altText,
};
