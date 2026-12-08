interface BrandLogoProps {
  size?: "sm" | "md" | "lg";
  showWordmark?: boolean;
  subtitle?: string;
}

const SIZE_CLASSES = {
  sm: {
    box: "h-7 w-7 rounded-lg",
    icon: "h-4 w-4",
    title: "text-sm",
  },
  md: {
    box: "h-9 w-9 rounded-xl",
    icon: "h-5 w-5",
    title: "text-base",
  },
  lg: {
    box: "h-12 w-12 rounded-2xl",
    icon: "h-6 w-6",
    title: "text-lg",
  },
};

export function BrandLogo({
  size = "md",
  showWordmark = true,
  subtitle,
}: BrandLogoProps) {
  const styles = SIZE_CLASSES[size];

  return (
    <div className="inline-flex items-center gap-2.5">
      <div
        className={`flex shrink-0 items-center justify-center border border-blue-200/80 bg-gradient-to-br from-blue-50 via-white to-indigo-50/80 shadow-2xs ${styles.box}`}
        aria-hidden="true"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          className={styles.icon}
          xmlns="http://www.w3.org/2000/svg"
        >
          <rect
            x="4"
            y="4"
            width="11"
            height="14"
            rx="2.5"
            className="fill-blue-100/90 stroke-blue-500"
            strokeWidth="1.5"
          />
          <rect
            x="9"
            y="6.5"
            width="11"
            height="13.5"
            rx="2.5"
            className="fill-white stroke-blue-700"
            strokeWidth="1.5"
          />
          <path
            d="M12 10.5H17M12 13.5H17M12 16.5H15"
            className="stroke-blue-600"
            strokeWidth="1.5"
            strokeLinecap="round"
          />
        </svg>
      </div>

      {showWordmark && (
        <div className="min-w-0 leading-tight">
          <span className={`block font-semibold tracking-tight text-zinc-900 ${styles.title}`}>
            SharingRAG
          </span>
          {subtitle && (
            <span className="block truncate text-[11px] font-normal text-zinc-500">
              {subtitle}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
