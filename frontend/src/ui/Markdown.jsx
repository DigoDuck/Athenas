import { Fragment } from "react";

// The Markdown subset study content uses (spec 4.1), rendered as React elements: no HTML from
// the text reaches the page, and links and images accept only http(s) or same-site paths.
// Covered: paragraphs, ### headings, lists, quotes, tables, rules, images with a caption, and
// inline bold, italic, code, links and bare URLs. Fenced code too: the reading screen gets it cut
// apart by the server, but a question or a card comes here whole.
// With `sources` (the subtopic's "Fontes", in order), a link to one of them becomes a numbered
// note that points to `#fonte-<n>`, so a citation never interrupts the sentence (D-051).
// With `item`, the text is one list item shown alone: a single line is inline text, as inside a
// list, so a `#` or `>` that opens it is not read as a block.
export default function Markdown({ text, sources, onCiteClick, item = false }) {
  const cited = sources?.length ? cite(text, sources) : text;
  return (
    <div className="ui-markdown">
      {item && !cited.includes("\n") ? (
        <p>{inline(cited, onCiteClick)}</p>
      ) : (
        blocks(cited, onCiteClick)
      )}
    </div>
  );
}

// Parentheses that open and close inside the address are part of it (Wikipedia).
const URL_SRC = /https?:\/\/(?:[^\s<>()\]]|\([^\s<>()]*\))+/.source;
const LINK_SRC = /(?:[^\s()]|\([^\s()]*\))+/.source;

// Rewrites each citation of a listed source as `[^n]`: "(fonte: <url>)", "([site](url))",
// "[label](url)" (the label stays), a bare URL, and the `[n]` the request asks AIs to write.
export function cite(text, sources) {
  const urls = sources.map(normalUrl);
  const note = (url) => {
    const n = urls.indexOf(normalUrl(url)) + 1;
    return n ? `[^${n}]` : null;
  };
  // Code keeps its brackets and URLs as written: `arr[1]` is not a citation.
  const notes = (part) =>
    part
      .replace(
        new RegExp(`\\s*(?<!\\])\\(\\s*(?:fontes?:?\\s*)?(?:\\[[^\\]]+\\]\\((${URL_SRC})\\)|<?(${URL_SRC})>?)\\s*\\)`, "giu"),
        (m, linked, bare) => note(linked ?? bare) ?? m,
      )
      .replace(new RegExp(`\\[([^\\]]+)\\]\\((${URL_SRC})\\)`, "gu"), (m, label, url) => {
        const n = note(url);
        return n ? `${label}${n}` : m;
      })
      .replace(new RegExp(`(?<![(<\\w])<?(${URL_SRC})>?`, "gu"), (m, url) => {
        const n = note(url);
        // A sentence's final period is not part of the URL.
        return n ? n + url.slice(trimUrl(url).length) : m;
      })
      .replace(/\s?\[(\d{1,2})\](?![(:])/g, (m, n) => (n >= 1 && n <= urls.length ? `[^${n}]` : m));
  return text
    .split(/(^[^\S\n]*(?:```[^]*?^[^\S\n]*```|~~~[^]*?^[^\S\n]*~~~)|`[^`\n]*`)/m)
    .map((part, i) => (i % 2 ? part : notes(part)))
    .join("");
}

function normalUrl(url) {
  return trimUrl(url).replace(/\/$/, "");
}

const LINKS = new RegExp(`\\[([^\\]]+)\\]\\((${LINK_SRC})\\)|<?(${URL_SRC})>?`, "g");

// Every URL found in a text, as written in a link or bare, in order and without repeats.
export function markdownLinks(text) {
  const links = new Map();
  for (const m of text.matchAll(LINKS)) {
    const url = trimUrl(m[2] ?? m[3]);
    if (safeUrl(url) && !links.has(url)) links.set(url, m[1] ?? null);
  }
  return [...links].map(([url, label]) => ({ url, label }));
}

const LIST_ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
const IMAGE_LINE = /^!\[([^\]]*)\]\((\S+?)(?:\s+"([^"]*)")?\)$/;
// No backtick after a backtick fence: "```ls``` lista" is inline code (as in the parser).
const FENCE = /^(?:(`{3,})[^`]*|(~{3,}).*)$/;
const TABLE_RULE = /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$/;

function blocks(text, onCiteClick) {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();
    const key = out.length;
    if (!trimmed) {
      i += 1;
    } else if (FENCE.test(trimmed)) {
      const [, ticks, tildes] = trimmed.match(FENCE);
      const fence = ticks ?? tildes;
      const indent = line.search(/\S/);
      const code = [];
      i += 1;
      // The closer is a run of the same character, at least as long; without one, all is code.
      while (i < lines.length && !(lines[i].trim().startsWith(fence) && !lines[i].trim().replaceAll(fence[0], ""))) {
        code.push(lines[i].slice(Math.min(indent, lines[i].search(/\S|$/))));
        i += 1;
      }
      i += 1;
      out.push(
        <pre key={key} tabIndex={0}>
          <code>{code.join("\n")}</code>
        </pre>,
      );
    } else if (/^#{1,6}\s/.test(trimmed)) {
      // The block's own heading is the h2, so headings inside it start at h3.
      const level = Math.min(Math.max(trimmed.match(/^#+/)[0].length, 3), 6);
      const Tag = `h${level}`;
      const rawTitle = trimmed.replace(/^#+\s+/, "");
      out.push(<Tag key={key}>{inline(rawTitle, onCiteClick)}</Tag>);
      i += 1;
    } else if (/^([-*_])(\s*\1){2,}$/.test(trimmed)) {
      out.push(<hr key={key} />);
      i += 1;
    } else if (IMAGE_LINE.test(trimmed)) {
      const [, alt, src, title] = trimmed.match(IMAGE_LINE);
      out.push(<Figure key={key} alt={alt} src={src} caption={title || alt} />);
      i += 1;
    } else if (trimmed.startsWith(">")) {
      const quoted = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) {
        quoted.push(lines[i].trim().replace(/^>\s?/, ""));
        i += 1;
      }
      out.push(<blockquote key={key}>{blocks(quoted.join("\n"), onCiteClick)}</blockquote>);
    } else if (trimmed.startsWith("|") && TABLE_RULE.test(lines[i + 1]?.trim() ?? "")) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(lines[i].trim());
        i += 1;
      }
      out.push(<Table key={key} rows={rows} onCiteClick={onCiteClick} />);
    } else if (LIST_ITEM.test(line)) {
      const indent = line.match(LIST_ITEM)[1].length;
      const ordered = /\d/.test(line.match(LIST_ITEM)[2]);
      const items = [];
      while (i < lines.length) {
        const item = lines[i].match(LIST_ITEM);
        if (item && item[1].length <= indent) {
          if (/\d/.test(item[2]) !== ordered) break;
          items.push([item[3]]);
          i += 1;
        } else if (items.length && lines[i].trim() && /^\s/.test(lines[i])) {
          // An indented line continues the item, nested lists included.
          items.at(-1).push(lines[i].slice(Math.min(indent + 2, lines[i].search(/\S/))));
          i += 1;
        } else {
          break;
        }
      }
      const List = ordered ? "ol" : "ul";
      const start = ordered ? parseInt(line.trim(), 10) : undefined;
      out.push(
        <List key={key} start={start !== 1 ? start : undefined}>
          {items.map((item, n) => (
            <li key={n}>
              {item.length === 1
                ? inline(item[0], onCiteClick)
                : blocks(item.join("\n"), onCiteClick)}
            </li>
          ))}
        </List>,
      );
    } else {
      const paragraph = [];
      while (i < lines.length && lines[i].trim() && !startsBlock(lines, i)) {
        paragraph.push(lines[i]);
        i += 1;
      }
      // Lines wrapped in the source make one flowing paragraph, as in CommonMark; a line that
      // ends in two spaces or a backslash keeps its break (DECISIONS.md D-034).
      out.push(
        <p key={key}>
          {paragraph.map((part, n) => (
            <Fragment key={n}>
              {n > 0 && (/( {2}|\\)$/.test(paragraph[n - 1]) ? <br /> : " ")}
              {inline(part.trim().replace(/\\$/, ""), onCiteClick)}
            </Fragment>
          ))}
        </p>,
      );
    }
  }
  return out;
}

function startsBlock(lines, i) {
  const trimmed = lines[i].trim();
  return (
    FENCE.test(trimmed) ||
    /^#{1,6}\s/.test(trimmed) ||
    /^([-*_])(\s*\1){2,}$/.test(trimmed) ||
    trimmed.startsWith(">") ||
    IMAGE_LINE.test(trimmed) ||
    LIST_ITEM.test(lines[i]) ||
    (trimmed.startsWith("|") && TABLE_RULE.test(lines[i + 1]?.trim() ?? ""))
  );
}

function Figure({ alt, src, caption }) {
  if (!safeUrl(src)) return <p>{alt}</p>;
  return (
    <figure>
      <img src={src} alt={alt} loading="lazy" />
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  );
}

function Table({ rows, onCiteClick }) {
  const cells = (row) =>
    row
      .replace(/^\||\|$/g, "")
      // A bar inside inline code (`int | str`) or escaped does not end the cell.
      .split(/(?<!\\)\|(?=(?:[^`]*`[^`]*`)*[^`]*$)/)
      .map((cell) => cell.trim().replaceAll("\\|", "|"));
  const [head, , ...body] = rows;
  return (
    <div className="ui-markdown__table">
      <table>
        <thead>
          <tr>
            {cells(head).map((cell, n) => (
              <th key={n}>{inline(cell, onCiteClick)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {body.map((row, r) => (
            <tr key={r}>
              {cells(row).map((cell, n) => (
                <td key={n}>{inline(cell, onCiteClick)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// One alternation, tried left to right; the first group that matched names the token.
const INLINE = new RegExp(
  [
    /`([^`]+)`/.source,
    /\[\^(\d+)\]/.source,
    `!\\[([^\\]]*)\\]\\((${LINK_SRC})\\)`,
    `\\[([^\\]]+)\\]\\((${LINK_SRC})(?:\\s+"[^"]*")?\\)`,
    /<(https?:\/\/[^\s>]+)>/.source,
    `(${URL_SRC})`,
    // `__init__` is a Python name far more often than a bold word, so one ASCII word stays as is.
    /\*\*(.+?)\*\*|(?<![\p{L}\p{N}_])__(?![a-z0-9_]+__)(.+?)__(?![\p{L}\p{N}_])/.source,
    /\*([^*\s](?:[^*]*?[^*\s])?)\*/.source,
    // `snake_case` is not italic: the underscores must sit outside a word.
    /(?<![\p{L}\p{N}_])_([^_\s](?:[^_]*?[^_\s])?)_(?![\p{L}\p{N}_])/.source,
  ].join("|"),
  "gu",
);

function inline(text, onCiteClick) {
  const out = [];
  let last = 0;
  for (const m of text.matchAll(INLINE)) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const key = m.index;
    const [, code, note, alt, src, label, href, auto, bare, bold, bold2, italic, italic2] = m;
    if (code !== undefined) {
      out.push(<code key={key}>{code}</code>);
    } else if (note !== undefined) {
      out.push(
        <sup key={key} className="ui-markdown__note">
          <a
            href={`#fonte-${note}`}
            aria-label={`Fonte ${note}`}
            onClick={
              onCiteClick
                ? (event) => {
                    event.preventDefault();
                    onCiteClick(Number(note), event.currentTarget);
                  }
                : toNote
            }
          >
            {note}
          </a>
        </sup>,
      );
    } else if (src !== undefined) {
      out.push(safeUrl(src) ? <img key={key} src={src} alt={alt} /> : alt);
    } else if (href !== undefined) {
      out.push(
        <Link key={key} href={href}>
          {inline(label, onCiteClick)}
        </Link>,
      );
    } else if (auto !== undefined || bare !== undefined) {
      const url = trimUrl(auto ?? bare);
      out.push(
        <Link key={key} href={url}>
          {url}
        </Link>,
      );
      // A sentence's final period is not part of the URL.
      if (bare !== undefined && url.length < bare.length) out.push(bare.slice(url.length));
    } else if (bold !== undefined || bold2 !== undefined) {
      out.push(<strong key={key}>{inline(bold ?? bold2, onCiteClick)}</strong>);
    } else {
      out.push(<em key={key}>{inline(italic ?? italic2, onCiteClick)}</em>);
    }
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out.map((part, n) => (typeof part === "string" ? <Fragment key={`t${n}`}>{part}</Fragment> : part));
}

// Navigation lives in the hash, so a note scrolls to its source and never follows the link,
// even when the page has no list to scroll to: `#fonte-1` is not a route.
function toNote(event) {
  event.preventDefault();
  const target = document.getElementById(event.currentTarget.hash.slice(1));
  if (!target) return;
  target.scrollIntoView({ behavior: "smooth", block: "center" });
  target.focus({ preventScroll: true });
}

function Link({ href, children }) {
  if (!safeUrl(href)) return children;
  const external = /^https?:/i.test(href);
  return (
    <a href={href} {...(external && { target: "_blank", rel: "noreferrer" })}>
      {children}
    </a>
  );
}

function trimUrl(url) {
  return url.replace(/[.,;:!?]+$/, "");
}

export function safeUrl(url) {
  // Browsers read `/\` as `//`, which leaves the site, and drop tabs and line breaks before that.
  return /^https?:\/\//i.test(url) || /^\/(?![/\\])\S*$/.test(url);
}
