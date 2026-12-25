import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

const heading = "text-base font-semibold tracking-tight not-first:mt-2";

// The page has headings of its own above these.
const components: Components = {
  h1: ({ children }) => <h3 className={heading}>{children}</h3>,
  h2: ({ children }) => <h3 className={heading}>{children}</h3>,
  h3: ({ children }) => <h3 className={heading}>{children}</h3>,
  h4: ({ children }) => <h3 className={heading}>{children}</h3>,
  h5: ({ children }) => <h3 className={heading}>{children}</h3>,
  h6: ({ children }) => <h3 className={heading}>{children}</h3>,
  ul: ({ children }) => <ul className="flex list-disc flex-col gap-1 pl-5">{children}</ul>,
  ol: ({ children, start }) => (
    <ol start={start} className="flex list-decimal flex-col gap-1 pl-5">
      {children}
    </ol>
  ),
  pre: ({ children }) => (
    <pre tabIndex={0} className="overflow-x-auto rounded-lg border border-line bg-background p-3 text-xs [&_code]:bg-transparent [&_code]:p-0">
      {children}
    </pre>
  ),
  code: ({ children }) => <code className="rounded bg-hover px-1 py-0.5 text-[0.9em]">{children}</code>,
  table: ({ children }) => (
    <div tabIndex={0} className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full text-sm">{children}</table>
    </div>
  ),
  th: ({ children, style }) => (
    <th style={style} className="border-b border-line px-3 py-2 text-left font-medium text-muted">
      {children}
    </th>
  ),
  td: ({ children, style }) => (
    <td style={style} className="px-3 py-2 tabular-nums in-[tr:not(:last-child)]:border-b in-[tr:not(:last-child)]:border-line">
      {children}
    </td>
  ),
};

/**
 * What an AI model wrote. Links and pictures in it stay plain words: something that it has read could
 * have talked it into them, to lead people elsewhere or to carry data out.
 */
export function Written({ text }: { text: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-3 wrap-anywhere">
      <Markdown remarkPlugins={[remarkGfm]} disallowedElements={["a", "img", "input"]} unwrapDisallowed components={components}>
        {text}
      </Markdown>
    </div>
  );
}
