/**
 * AEGIS LOOP — GSAP Animation Utilities
 *
 * Centralized, reusable animation functions. All respect prefers-reduced-motion.
 * Import and call these from components — never scatter raw gsap.to() calls.
 */

import gsap from 'gsap';

/** Check if user prefers reduced motion */
function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined') return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** Fade in + slide up on mount */
export function fadeInUp(element: Element | null, delay = 0): gsap.core.Tween | null {
  if (!element || prefersReducedMotion()) {
    if (element) {
      gsap.set(element, { opacity: 1, y: 0 });
    }
    return null;
  }
  return gsap.fromTo(
    element,
    { opacity: 0, y: 16 },
    { opacity: 1, y: 0, duration: 0.5, delay, ease: 'power2.out' }
  );
}

/** Stagger children cards into view */
export function staggerCards(container: Element | null, stagger = 0.08): gsap.core.Tween | null {
  if (!container || prefersReducedMotion()) {
    if (container) {
      const children = container.children;
      for (let i = 0; i < children.length; i++) {
        gsap.set(children[i], { opacity: 1, y: 0 });
      }
    }
    return null;
  }
  return gsap.fromTo(
    container.children,
    { opacity: 0, y: 20 },
    { opacity: 1, y: 0, duration: 0.45, stagger, ease: 'power2.out' }
  );
}

/** Subtle highlight pulse when a value changes */
export function pulseHighlight(element: Element | null): gsap.core.Timeline | null {
  if (!element || prefersReducedMotion()) return null;
  const tl = gsap.timeline();
  tl.to(element, {
    backgroundColor: 'rgba(99,102,241,0.12)',
    duration: 0.2,
    ease: 'power1.in',
  }).to(element, {
    backgroundColor: 'transparent',
    duration: 0.6,
    ease: 'power1.out',
  });
  return tl;
}

/** New row slides in from left with fade */
export function slideInRow(element: Element | null): gsap.core.Tween | null {
  if (!element || prefersReducedMotion()) {
    if (element) gsap.set(element, { opacity: 1, x: 0 });
    return null;
  }
  return gsap.fromTo(
    element,
    { opacity: 0, x: -12 },
    { opacity: 1, x: 0, duration: 0.35, ease: 'power2.out' }
  );
}

/** Scale-in entrance (modals, popups) */
export function scaleIn(element: Element | null): gsap.core.Tween | null {
  if (!element || prefersReducedMotion()) {
    if (element) gsap.set(element, { opacity: 1, scale: 1 });
    return null;
  }
  return gsap.fromTo(
    element,
    { opacity: 0, scale: 0.95 },
    { opacity: 1, scale: 1, duration: 0.3, ease: 'power2.out' }
  );
}

/** Animate a number from `from` to `to` in an element's textContent */
export function countTo(
  element: Element | null,
  from: number,
  to: number,
  duration = 0.8,
  decimals = 2
): gsap.core.Tween | null {
  if (!element || prefersReducedMotion()) {
    if (element) element.textContent = to.toFixed(decimals);
    return null;
  }
  const obj = { value: from };
  return gsap.to(obj, {
    value: to,
    duration,
    ease: 'power2.out',
    onUpdate: () => {
      element.textContent = obj.value.toFixed(decimals);
    },
  });
}
