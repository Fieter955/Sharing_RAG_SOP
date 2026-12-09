"use client";

import { type RefObject, useEffect, useRef, useState } from "react";

interface MobileViewportState {
  isKeyboardOpen: boolean;
}

function findScrollableAncestor(target: EventTarget | null): HTMLElement | null {
  let current: HTMLElement | null =
    target instanceof HTMLElement
      ? target
      : target instanceof Node
        ? target.parentElement
        : null;

  while (current && current !== document.body && current !== document.documentElement) {
    const style = window.getComputedStyle(current);
    const overflowY = style.overflowY;
    if (
      (overflowY === "auto" || overflowY === "scroll") &&
      current.scrollHeight > current.clientHeight + 1
    ) {
      return current;
    }
    current = current.parentElement;
  }

  return null;
}

export function useMobileViewport(
  containerRef?: RefObject<HTMLElement | null>
): MobileViewportState {
  const [isKeyboardOpen, setIsKeyboardOpen] = useState(false);

  const baselineHeightRef = useRef(0);
  const lastWidthRef = useRef(0);
  const rafIdRef = useRef<number | null>(null);

  useEffect(() => {
    const html = document.documentElement;
    const body = document.body;

    const prevHtmlOverflow = html.style.overflow;
    const prevHtmlHeight = html.style.height;
    const prevHtmlOverscroll = html.style.overscrollBehavior;

    const prevBodyPosition = body.style.position;
    const prevBodyInset = body.style.inset;
    const prevBodyWidth = body.style.width;
    const prevBodyHeight = body.style.height;
    const prevBodyOverflow = body.style.overflow;
    const prevBodyOverscroll = body.style.overscrollBehavior;

    html.style.overflow = "hidden";
    html.style.height = "100%";
    html.style.overscrollBehavior = "none";

    body.style.position = "fixed";
    body.style.inset = "0";
    body.style.width = "100%";
    body.style.height = "100%";
    body.style.overflow = "hidden";
    body.style.overscrollBehavior = "none";

    const initialVv = window.visualViewport;
    lastWidthRef.current = Math.round(
      initialVv ? initialVv.width : window.innerWidth
    );
    baselineHeightRef.current = Math.max(
      window.innerHeight,
      Math.round(initialVv ? initialVv.height : window.innerHeight)
    );

    const timers = new Set<number>();
    let lastTouchY = 0;

    const syncViewport = () => {
      rafIdRef.current = null;

      const vv = window.visualViewport;
      const currentWidth = Math.round(vv ? vv.width : window.innerWidth);
      const height = Math.round(vv ? vv.height : window.innerHeight);
      const offsetTop = Math.max(0, Math.round(vv ? vv.offsetTop : 0));

      if (Math.abs(currentWidth - lastWidthRef.current) > 2) {
        lastWidthRef.current = currentWidth;
        baselineHeightRef.current = Math.max(window.innerHeight, height);
      } else {
        const candidateBaseline = Math.max(window.innerHeight, height);
        if (candidateBaseline > baselineHeightRef.current) {
          baselineHeightRef.current = candidateBaseline;
        }
      }

      const container = containerRef?.current;
      if (container) {
        container.style.height = `${height}px`;
        container.style.transform =
          offsetTop > 0 ? `translate3d(0, ${offsetTop}px, 0)` : "";
      }

      if (window.scrollY !== 0) {
        window.scrollTo(0, 0);
      }

      const isTouchOrMobile = window.matchMedia("(max-width: 1023px)").matches;
      const nextKeyboardOpen =
        isTouchOrMobile &&
        (window.innerHeight - height > 120 ||
          baselineHeightRef.current - height > 150);

      setIsKeyboardOpen((prev) =>
        prev === nextKeyboardOpen ? prev : nextKeyboardOpen
      );
    };

    const scheduleSync = () => {
      if (rafIdRef.current !== null) {
        return;
      }
      rafIdRef.current = window.requestAnimationFrame(syncViewport);
    };

    const handleFocusIn = () => {
      scheduleSync();
      for (const delay of [150, 350]) {
        const timerId = window.setTimeout(() => {
          timers.delete(timerId);
          scheduleSync();
        }, delay);
        timers.add(timerId);
      }
    };

    const handleTouchStart = (event: TouchEvent) => {
      if (event.touches.length === 1) {
        lastTouchY = event.touches[0].clientY;
      }
    };

    const handleTouchMove = (event: TouchEvent) => {
      if (event.touches.length !== 1) {
        return;
      }
      const currentY = event.touches[0].clientY;
      const deltaY = currentY - lastTouchY;
      lastTouchY = currentY;

      const scrollable = findScrollableAncestor(event.target);
      if (!scrollable) {
        event.preventDefault();
        return;
      }

      const atTop = scrollable.scrollTop <= 0;
      const atBottom =
        scrollable.scrollTop + scrollable.clientHeight >=
        scrollable.scrollHeight - 1;

      if ((deltaY > 0 && atTop) || (deltaY < 0 && atBottom)) {
        event.preventDefault();
      }
    };

    scheduleSync();

    const vv = window.visualViewport;
    vv?.addEventListener("resize", scheduleSync);
    vv?.addEventListener("scroll", scheduleSync);
    window.addEventListener("resize", scheduleSync);
    window.addEventListener("orientationchange", scheduleSync);
    document.addEventListener("focusin", handleFocusIn);
    document.addEventListener("touchstart", handleTouchStart, { passive: true });
    document.addEventListener("touchmove", handleTouchMove, { passive: false });

    return () => {
      if (rafIdRef.current !== null) {
        window.cancelAnimationFrame(rafIdRef.current);
      }
      for (const timerId of timers) {
        window.clearTimeout(timerId);
      }
      timers.clear();

      vv?.removeEventListener("resize", scheduleSync);
      vv?.removeEventListener("scroll", scheduleSync);
      window.removeEventListener("resize", scheduleSync);
      window.removeEventListener("orientationchange", scheduleSync);
      document.removeEventListener("focusin", handleFocusIn);
      document.removeEventListener("touchstart", handleTouchStart);
      document.removeEventListener("touchmove", handleTouchMove);

      html.style.overflow = prevHtmlOverflow;
      html.style.height = prevHtmlHeight;
      html.style.overscrollBehavior = prevHtmlOverscroll;

      body.style.position = prevBodyPosition;
      body.style.inset = prevBodyInset;
      body.style.width = prevBodyWidth;
      body.style.height = prevBodyHeight;
      body.style.overflow = prevBodyOverflow;
      body.style.overscrollBehavior = prevBodyOverscroll;
    };
  }, [containerRef]);

  return { isKeyboardOpen };
}
