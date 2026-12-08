"use client";

import { useEffect, useRef, useState } from "react";

interface MobileViewportState {
  viewportHeight: number | null;
  viewportOffsetTop: number;
  isKeyboardOpen: boolean;
}

export function useMobileViewport(): MobileViewportState {
  const [state, setState] = useState<MobileViewportState>({
    viewportHeight: null,
    viewportOffsetTop: 0,
    isKeyboardOpen: false,
  });

  const baselineHeightRef = useRef(0);
  const lastWidthRef = useRef(0);
  const rafIdRef = useRef<number | null>(null);

  useEffect(() => {
    const html = document.documentElement;
    const body = document.body;

    const prevHtmlOverflow = html.style.overflow;
    const prevHtmlOverscroll = html.style.overscrollBehavior;
    const prevBodyOverflow = body.style.overflow;
    const prevBodyOverscroll = body.style.overscrollBehavior;

    html.style.overflow = "hidden";
    html.style.overscrollBehavior = "none";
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

      const isTouchOrMobile = window.matchMedia("(max-width: 1023px)").matches;
      const isKeyboardOpen =
        isTouchOrMobile &&
        (window.innerHeight - height > 120 ||
          baselineHeightRef.current - height > 150);

      if (window.scrollY !== 0) {
        window.scrollTo(0, 0);
      }

      setState((prev) => {
        if (
          prev.viewportHeight === height &&
          prev.viewportOffsetTop === offsetTop &&
          prev.isKeyboardOpen === isKeyboardOpen
        ) {
          return prev;
        }
        return {
          viewportHeight: height,
          viewportOffsetTop: offsetTop,
          isKeyboardOpen,
        };
      });
    };

    const scheduleSync = () => {
      if (rafIdRef.current !== null) {
        return;
      }
      rafIdRef.current = window.requestAnimationFrame(syncViewport);
    };

    scheduleSync();

    const vv = window.visualViewport;
    vv?.addEventListener("resize", scheduleSync);
    vv?.addEventListener("scroll", scheduleSync);
    window.addEventListener("resize", scheduleSync);
    window.addEventListener("orientationchange", scheduleSync);

    return () => {
      if (rafIdRef.current !== null) {
        window.cancelAnimationFrame(rafIdRef.current);
      }
      vv?.removeEventListener("resize", scheduleSync);
      vv?.removeEventListener("scroll", scheduleSync);
      window.removeEventListener("resize", scheduleSync);
      window.removeEventListener("orientationchange", scheduleSync);

      html.style.overflow = prevHtmlOverflow;
      html.style.overscrollBehavior = prevHtmlOverscroll;
      body.style.overflow = prevBodyOverflow;
      body.style.overscrollBehavior = prevBodyOverscroll;
    };
  }, []);

  return state;
}
