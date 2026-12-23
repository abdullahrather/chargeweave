const cables = Array.from({ length: 9 }, (_, i) => i);
const spacing = 64;
const width = 32;
/** How much of a cable is hidden where it passes under another one. */
const hidden = width + 14;
const length = cables.length * spacing;
const charged = 4;

/** Every second crossing, a cable passes under. Neighbours do so at the other crossings. */
function dashes(cable: number, upright: boolean) {
  const firstUnder = (cable + (upright ? 1 : 0)) % 2;
  return {
    strokeDasharray: `${2 * spacing - hidden} ${hidden}`,
    strokeDashoffset: 2 * spacing - hidden - (firstUnder * spacing + spacing / 2 - hidden / 2),
  };
}

/** The logo's weave as a picture that fills its box: charge runs along one cable when it appears. For dark backgrounds. */
export function Weave({ className }: { className?: string }) {
  const at = (cable: number) => cable * spacing + spacing / 2;
  const chargedLine = <path d={`M${at(charged)} 0V${length}`} strokeWidth={width} {...dashes(charged, true)} />;
  return (
    <svg aria-hidden viewBox={`96 96 ${length - 192} ${length - 192}`} preserveAspectRatio="xMidYMid slice" className={className} fill="none">
      <defs>
        <linearGradient id="weave-charge" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity="0" />
          <stop offset="0.85" stopColor="#fff" stopOpacity="0.9" />
          <stop offset="1" stopColor="#fff" stopOpacity="0" />
        </linearGradient>
        <mask id="weave-cable" maskUnits="userSpaceOnUse" x="0" y="0" width={length} height={length}>
          <g stroke="#fff">{chargedLine}</g>
        </mask>
      </defs>
      <g transform={`rotate(45 ${length / 2} ${length / 2})`}>
        <g className="stroke-weave" strokeWidth={width}>
          {cables.map((cable) => (
            <path key={cable} d={`M0 ${at(cable)}H${length}`} {...dashes(cable, false)} />
          ))}
          {cables
            .filter((cable) => cable !== charged)
            .map((cable) => (
              <path key={cable} d={`M${at(cable)} 0V${length}`} {...dashes(cable, true)} />
            ))}
        </g>
        <g className="stroke-charge">{chargedLine}</g>
        <g mask="url(#weave-cable)">
          <rect className="animate-charge" x={at(charged) - width / 2} y={-160} width={width} height="160" fill="url(#weave-charge)" />
        </g>
      </g>
    </svg>
  );
}
