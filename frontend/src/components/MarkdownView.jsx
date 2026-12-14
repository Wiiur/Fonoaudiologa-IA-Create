import React from "react";

// Minimal markdown-to-HTML renderer for clinical content (Copiloto answers,
// voice-analysis readings). Supports: # ## ### headers, **bold**, *italic*,
// `code`, - lists, 1. ordered, > quotes, | tables |, --- hr, paragraphs.
// Styling lives in .prose-clinical (index.css): ink headings, ink-soft body.
// Headings are demoted one level so rendered text never competes with the
// page's own h1.
export default function MarkdownView({ content = "", className = "" }) {
  const html = renderMarkdown(content);
  return (
    <div
      className={`prose-clinical text-sm ${className}`}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

function esc(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function inline(s) {
  let out = esc(s);
  out = out.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\*(.+?)\*/g, "<em>$1</em>");
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  return out;
}

function splitRow(line) {
  return line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((c) => c.trim());
}

function isTableSeparator(line) {
  return /^\s*\|?[\s:|-]+\|?\s*$/.test(line) && line.includes("-");
}

function renderMarkdown(md) {
  const lines = md.split(/\r?\n/);
  const out = [];
  let list = null; // 'ul' | 'ol' | null
  let para = [];

  const flushPara = () => {
    if (para.length) {
      out.push("<p>" + inline(para.join(" ")) + "</p>");
      para = [];
    }
  };
  const closeList = () => {
    if (list) {
      out.push(`</${list}>`);
      list = null;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trimEnd();
    if (!line.trim()) {
      flushPara();
      closeList();
      continue;
    }
    if (/^#{1,4}\s/.test(line)) {
      flushPara();
      closeList();
      const level = Math.min(4, line.match(/^#+/)[0].length + 1);
      const text = line.replace(/^#+\s/, "");
      out.push(`<h${level}>${inline(text)}</h${level}>`);
      continue;
    }
    if (/^---+$/.test(line)) {
      flushPara();
      closeList();
      out.push("<hr/>");
      continue;
    }
    // Table: header row followed by a |---|---| separator row.
    if (line.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      flushPara();
      closeList();
      const head = splitRow(line);
      const rows = [];
      i += 2;
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
        rows.push(splitRow(lines[i]));
        i++;
      }
      i--; // step back: outer loop advances past the last row
      const thead = head.map((c) => `<th>${inline(c)}</th>`).join("");
      const tbody = rows
        .map((r) => "<tr>" + head.map((_, c) => `<td>${inline(r[c] || "")}</td>`).join("") + "</tr>")
        .join("");
      out.push(
        `<div class="overflow-x-auto"><table><thead><tr>${thead}</tr></thead><tbody>${tbody}</tbody></table></div>`
      );
      continue;
    }
    if (/^\s*>\s?/.test(line)) {
      flushPara();
      closeList();
      const quote = [line.replace(/^\s*>\s?/, "")];
      while (i + 1 < lines.length && /^\s*>\s?/.test(lines[i + 1])) {
        i++;
        quote.push(lines[i].replace(/^\s*>\s?/, ""));
      }
      out.push(`<blockquote><p>${inline(quote.join(" "))}</p></blockquote>`);
      continue;
    }
    if (/^\s*[-*]\s+/.test(line)) {
      flushPara();
      if (list !== "ul") { closeList(); out.push("<ul>"); list = "ul"; }
      out.push("<li>" + inline(line.replace(/^\s*[-*]\s+/, "")) + "</li>");
      continue;
    }
    if (/^\s*\d+\.\s+/.test(line)) {
      flushPara();
      if (list !== "ol") { closeList(); out.push("<ol>"); list = "ol"; }
      out.push("<li>" + inline(line.replace(/^\s*\d+\.\s+/, "")) + "</li>");
      continue;
    }
    para.push(line);
  }
  flushPara();
  closeList();
  return out.join("\n");
}
