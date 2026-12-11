"use strict";

let callbacks = [];
let running = false;

function resize() {
    if (!running) {
        running = true;
        if (window.requestAnimationFrame) {
            window.requestAnimationFrame(runCallbacks);
        } else {
            setTimeout(runCallbacks, 66);
        }
    }
}

function runCallbacks() {
    // Reset first and isolate each callback, so one failing callback can
    // neither stop the others nor block every later resize.
    running = false;
    for (const callback of [...callbacks]) {
        try {
            callback();
        } catch (e) {
            console.error(e);
        }
    }
}

function add(callback) {
    callbacks.push(callback);
}

function remove(callback) {
    callbacks = callbacks.filter((c) => c !== callback);
}

window.addEventListener("resize", resize);
module.exports = { add: add, remove: remove };
