import { useEffect, useRef } from "react";

interface SkillsCatalogMoreProps {
  /** Asked once, when the end of the list is about to be seen. */
  onNear: () => void;
}

/**
 * The end of a list that grows as it is read. It asks for the next cards once,
 * when it is about to be seen, and then is done: the list gives the next one a
 * new `key`, so that it asks again if the screen still reaches that far.
 */
export default function SkillsCatalogMore({ onNear }: SkillsCatalogMoreProps) {
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = end.current;

    if (!element) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;

        observer.disconnect();
        onNear();
      },
      { rootMargin: "400px" },
    );

    observer.observe(element);

    return () => observer.disconnect();
  }, [onNear]);

  return <div ref={end} aria-hidden="true" className="h-px" />;
}
