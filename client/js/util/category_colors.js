"use strict";

// Tag and pool category colours are chosen per instance by administrators.
// No single colour reaches 4.5:1 on both the light theme's pale grounds and
// the dark theme's navy ones, so each theme shows the category's hue at the
// nearest lightness that reaches 4.5:1 there (docs/WEB_SPEC.md §3). A value
// that is not an opaque colour gets no rule, so its names take the theme's
// link colour, like the default category's.

const MINIMUM_RATIO = 4.5;

// The darkest light-theme and the lightest dark-theme background that
// category-coloured names appear on: the active fills in colors.styl.
const LIGHT_BACKGROUND = [0xd6, 0xec, 0xfb];
const DARK_BACKGROUND = [0x22, 0x35, 0x5a];

function _channel(value) {
    const v = value / 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
}

function _luminance(rgb) {
    return (
        0.2126 * _channel(rgb[0]) +
        0.7152 * _channel(rgb[1]) +
        0.0722 * _channel(rgb[2])
    );
}

function _ratio(a, b) {
    const [x, y] = [_luminance(a), _luminance(b)].sort((p, q) => q - p);
    return (x + 0.05) / (y + 0.05);
}

// An opaque CSS colour as [r, g, b]; null for a value the browser rejects
// (such as upstream's "default") or a colour with any transparency, such as
// "transparent", "#0000" or "rgba(255, 0, 0, 0.5)".
function _parse(value) {
    const canvas = document.createElement("canvas");
    const context = canvas.getContext ? canvas.getContext("2d") : null;
    if (!context || typeof value !== "string") {
        return null;
    }
    const sentinels = ["#010203", "#030201"];
    const results = sentinels.map((sentinel) => {
        context.fillStyle = sentinel;
        context.fillStyle = value;
        return context.fillStyle;
    });
    if (results[0] !== results[1]) {
        return null;
    }
    const match = /^#([0-9a-f]{6})$/i.exec(results[0]);
    if (!match) {
        return null;
    }
    return [0, 2, 4].map((i) => parseInt(match[1].substr(i, 2), 16));
}

function _toHsl(rgb) {
    const [r, g, b] = rgb.map((v) => v / 255);
    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    const l = (max + min) / 2;
    if (max === min) {
        return [0, 0, l];
    }
    const d = max - min;
    const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    let h;
    if (max === r) {
        h = (g - b) / d + (g < b ? 6 : 0);
    } else if (max === g) {
        h = (b - r) / d + 2;
    } else {
        h = (r - g) / d + 4;
    }
    return [h / 6, s, l];
}

function _fromHsl(hsl) {
    const [h, s, l] = hsl;
    if (s === 0) {
        return [l, l, l].map((v) => Math.round(v * 255));
    }
    const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
    const p = 2 * l - q;
    const hue = (t) => {
        if (t < 0) t += 1;
        if (t > 1) t -= 1;
        if (t < 1 / 6) return p + (q - p) * 6 * t;
        if (t < 1 / 2) return q;
        if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
        return p;
    };
    return [hue(h + 1 / 3), hue(h), hue(h - 1 / 3)].map((v) =>
        Math.round(v * 255)
    );
}

function _hex(rgb) {
    return "#" + rgb.map((v) => v.toString(16).padStart(2, "0")).join("");
}

// The colour with the same hue and saturation, darkened (towards: 0) or
// lightened (towards: 1) just enough to reach the ratio on the background.
// Lightness moves luminance monotonically, and black or white always passes.
function _adjust(rgb, background, towards) {
    if (_ratio(rgb, background) >= MINIMUM_RATIO) {
        return rgb;
    }
    const [h, s, l] = _toHsl(rgb);
    let passing = towards;
    let failing = l;
    for (let i = 0; i < 24; i++) {
        const middle = (passing + failing) / 2;
        if (_ratio(_fromHsl([h, s, middle]), background) >= MINIMUM_RATIO) {
            passing = middle;
        } else {
            failing = middle;
        }
    }
    const result = _fromHsl([h, s, passing]);
    return _ratio(result, background) >= MINIMUM_RATIO
        ? result
        : _fromHsl([h, s, towards]);
}

// CSS rules colouring the class `ruleName` in each theme; none for a value
// that is not an opaque colour. The stored value and the settings preview
// are left as entered.
function categoryColorRules(ruleName, color) {
    const rgb = _parse(color);
    if (!rgb) {
        return [];
    }
    const light = _hex(_adjust(rgb, LIGHT_BACKGROUND, 0));
    const dark = _hex(_adjust(rgb, DARK_BACKGROUND, 1));
    return [
        `.${ruleName} { color: ${light} }`,
        `:where(.darktheme) .${ruleName} { color: ${dark} }`,
    ];
}

module.exports = {
    categoryColorRules: categoryColorRules,
};
