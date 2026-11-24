/* Exit motion for surfaces that already animate in (modals, drawers, popovers, menus).
   Code keeps writing `element.hidden = true`; for these surfaces the element stays painted
   (inert, data-motion-leaving) while the exit animation in modal_surfaces.css runs, then it
   is really hidden. `hidden` reads true at once, so existing logic is unchanged, and
   `hidden = false` during the exit cancels it. Reduced motion skips the exit. */
(() => {
    'use strict';
    const native = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'hidden');
    if (!native?.get || !native?.set || window.AutoPostMotion) return;
    const SURFACES = [
        '.app-modal-overlay', '.settings-overlay', '.video-detail-overlay', '.batch-review-overlay',
        '.video-group-overlay', '.workspace-detail-overlay', '.central-admin-overlay',
        '.datetime-popover', '.themed-select-menu', '.ui-select-popover', '.time-dropdown-menu',
        '.video-group-menu', '.upload-map-context',
    ].join(',');
    const LONGEST_MS = 260;  // Fallback when animationend never fires (display change, tab in background).
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)');
    const leaving = new WeakMap();

    function settle(element, hide) {
        const state = leaving.get(element);
        if (!state) return;
        clearTimeout(state.timer);
        element.removeEventListener('animationend', state.end);
        leaving.delete(element);
        element.removeAttribute('data-motion-leaving');
        if (!state.wasInert) element.inert = false;
        native.set.call(element, hide);
    }

    function shouldAnimate(element) {
        return !window.AutoPostMotion.disabled && !reduce?.matches && !document.hidden && element.isConnected
            && element.matches(SURFACES) && element.getClientRects().length > 0;
    }

    Object.defineProperty(HTMLElement.prototype, 'hidden', {
        configurable: true,
        enumerable: native.enumerable,
        get() { return leaving.has(this) || native.get.call(this); },
        set(value) {
            if (!value) {
                if (leaving.has(this)) settle(this, false);
                else native.set.call(this, value);
                return;
            }
            if (leaving.has(this)) return;
            if (native.get.call(this) || !shouldAnimate(this)) { native.set.call(this, value); return; }
            const state = {
                wasInert: this.inert,
                end: event => { if (event.target === this) settle(this, true); },
                timer: setTimeout(() => settle(this, true), LONGEST_MS),
            };
            leaving.set(this, state);
            this.inert = true;
            this.setAttribute('data-motion-leaving', '');
            this.addEventListener('animationend', state.end);
        },
    });

    window.AutoPostMotion = { disabled: false, SURFACES, finish: element => settle(element, true) };
})();
