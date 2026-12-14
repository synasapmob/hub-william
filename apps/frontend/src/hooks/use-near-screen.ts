import { useEffect, useRef, useState } from "react";

/**
 * Whether an element is on the screen or about to be, for the things that cost
 * something while they run: a video, a timer, a long list. `near` is true while
 * it is within `margin` of the screen, and `seen` stays true once it has been,
 * so what was loaded is not thrown away by scrolling past it.
 */
export default function useNearScreen<T extends Element>(margin = "200px") {
  const ref = useRef<T>(null);
  const [near, setNear] = useState(false);
  const [seen, setSeen] = useState(false);

  useEffect(() => {
    const element = ref.current;

    if (!element) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        setNear(entry.isIntersecting);

        if (entry.isIntersecting) setSeen(true);
      },
      { rootMargin: margin },
    );

    observer.observe(element);

    return () => observer.disconnect();
  }, [margin]);

  return { ref, near, seen };
}
