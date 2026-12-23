/** The mark: four charging cables woven into a net, one of them carrying the charge. Same drawing as brand/logo.svg. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="5 5 54 54" className={className}>
      <g transform="rotate(45 32 32)">
        <path
          className="fill-mark"
          d="M11 18.5h5v9h-5a4.5 4.5 0 0 1 0-9ZM30 18.5h23a4.5 4.5 0 0 1 0 9H30ZM27.5 11v23h-9V11a4.5 4.5 0 0 1 9 0ZM27.5 48v5a4.5 4.5 0 0 1-9 0v-5ZM11 36.5h23v9H11a4.5 4.5 0 0 1 0-9ZM48 36.5h5a4.5 4.5 0 0 1 0 9h-5Z"
        />
        <path className="fill-mark-charge" d="M45.5 11v5h-9v-5a4.5 4.5 0 0 1 9 0ZM45.5 30v23a4.5 4.5 0 0 1-9 0V30Z" />
      </g>
    </svg>
  );
}
