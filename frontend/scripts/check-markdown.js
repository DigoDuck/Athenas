// Self-check for src/ui/Markdown.jsx, the trust boundary for AI-written study text (D-031).
// Run with `npm run check:markdown`; it loads the component through Vite, so no test runner.
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const vite = await createServer({ server: { middlewareMode: true }, appType: "custom", logLevel: "error" });
try {
  const { default: Markdown, markdownLinks, cite, safeUrl } = await vite.ssrLoadModule("/src/ui/Markdown.jsx");
  const html = (text) => renderToStaticMarkup(createElement(Markdown, { text }));

  // Formatting the content actually uses.
  assert.match(html("Um **termo** e *ênfase* com `code`."), /<strong>termo<\/strong>.*<em>ênfase<\/em>.*<code>code<\/code>/);
  assert.match(html("nome_completo e snake_case"), /^<div class="ui-markdown"><p>nome_completo e snake_case<\/p><\/div>$/);
  assert.match(html("1. um\n2. dois\n   - filho"), /<ol><li>um<\/li><li><p>dois<\/p><ul><li>filho<\/li><\/ul><\/li><\/ol>/);
  // Hard-wrapped lines flow as one paragraph; two trailing spaces or a backslash keep a break.
  assert.match(html("uma frase\nquebrada"), /<p>uma frase quebrada<\/p>/);
  assert.match(html("linha um  \nlinha dois\\\nlinha três"), /<p>linha um<br\/>linha dois<br\/>linha três<\/p>/);
  assert.match(html("| a | b |\n| --- | --- |\n| 1 | 2 |"), /<th>a<\/th>.*<td>2<\/td>/);
  assert.match(html('![Diagrama](/media/x.png "Legenda")'), /<img src="\/media\/x.png" alt="Diagrama".*<figcaption>Legenda<\/figcaption>/);
  assert.match(html("Veja https://a.org/x."), /<a href="https:\/\/a.org\/x" target="_blank" rel="noreferrer">https:\/\/a.org\/x<\/a>\./);

  // Fenced code is shown as written, with nothing in it read as Markdown or as a citation.
  const fenced = "Leia:\n```python\ndef __init__(self):\n    # [1] **não**\n\n    pass\n```\nFim.";
  const code = /<p>Leia:<\/p><pre tabindex="0"><code>def __init__\(self\):\n {4}# \[1\] \*\*não\*\*\n\n {4}pass<\/code><\/pre><p>Fim\.<\/p>/;
  assert.match(html(fenced), code);
  assert.match(renderToStaticMarkup(createElement(Markdown, { text: fenced, sources: ["https://a.org"] })), code);
  assert.match(html("~~~\n```\n~~~"), /<code>```<\/code>/);
  assert.match(html("```ls``` lista"), /<p>.*lista<\/p>/);
  // A Python name keeps its underscores; a phrase between them is still bold.
  assert.match(html("O __init__ de a.__class__ e __muito importante__"), /O __init__ de a\.__class__ e <strong>muito importante<\/strong>/);
  assert.match(html("| a | b |\n| --- | --- |\n| `int | str` | x \\| y |"), /<td><code>int \| str<\/code><\/td><td>x \| y<\/td>/);
  // An address keeps its own parentheses, and the sentence keeps the ones around it.
  const wiki = "https://pt.wikipedia.org/wiki/Python_(linguagem)";
  assert.match(html(`[Python](${wiki}) e (${wiki}).`), /href="[^"]*_\(linguagem\)"[^>]*>Python<\/a> e \(<a href="[^"]*_\(linguagem\)"[^>]*>[^<]*<\/a>\)\./);
  assert.equal(cite(`Fato (${wiki}).`, [wiki]), "Fato[^1].");
  assert.deepEqual(markdownLinks(`- [Python](${wiki})`), [{ url: wiki, label: "Python" }]);

  // No HTML from the text reaches the page: it is escaped as text.
  const injected = html('<script>alert(1)</script> <img src=x onerror="alert(1)">');
  assert.doesNotMatch(injected, /<script|<img/);
  assert.match(injected, /&lt;script&gt;/);

  // Links and images take only http(s) or same-site paths.
  for (const url of ["javascript:alert(1)", "JaVaScRiPt:alert(1)", "data:text/html,x", "//evil.example/x", "/\\evil.example/x", "vbscript:x"]) {
    const out = html(`[link](${url}) ![img](${url})\n\n![fig](${url})`);
    assert.doesNotMatch(out, /href=|src=/, `${url} must not become a link or image: ${out}`);
  }
  assert.ok(!safeUrl("/\t/evil.example/x") && safeUrl("/api/images/x/"));
  assert.deepEqual(
    markdownLinks("[A](https://a.org) javascript:x https://b.org/y. [C](data:x)").map((l) => l.url),
    ["https://a.org", "https://b.org/y"],
  );

  // A citation of a listed source becomes a numbered note, never a link inside the sentence (D-051).
  const sources = ["https://a.org/x/", "https://b.org/y"];
  assert.equal(cite("A doc ([a.org](https://a.org/x/)) diz.", sources), "A doc[^1] diz.");
  assert.equal(cite("inteiro (fonte: https://b.org/y).", sources), "inteiro[^2].");
  assert.equal(cite("[o guia](https://b.org/y) e https://a.org/x.", sources), "o guia[^2] e [^1].");
  assert.equal(cite("como diz [2], não [3]", sources), "como diz[^2], não [3]");
  assert.equal(cite("`arr[1]` e [outro](https://c.org)", sources), "`arr[1]` e [outro](https://c.org)");
  assert.match(
    renderToStaticMarkup(createElement(Markdown, { text: "Fato [1].", sources })),
    /Fato<sup class="ui-markdown__note"><a href="#fonte-1" aria-label="Fonte 1">1<\/a><\/sup>\./,
  );

  // As one list item (a key idea of Prática, D-081): a single line is inline text, as inside a
  // list, so a `#`, `>` or `+` that opens it stays on the page.
  const item = (text) => renderToStaticMarkup(createElement(Markdown, { text, item: true }));
  assert.equal(item("# inicia um comentário"), '<div class="ui-markdown"><p># inicia um comentário</p></div>');
  assert.equal(item("> compara se é **maior**"), '<div class="ui-markdown"><p>&gt; compara se é <strong>maior</strong></p></div>');
  assert.equal(item("+ soma dois números"), '<div class="ui-markdown"><p>+ soma dois números</p></div>');
  assert.equal(item("Uma ideia comum."), html("Uma ideia comum."));
  assert.equal(item("Duas partes:\n- uma\n- outra"), html("Duas partes:\n- uma\n- outra"));
  console.log("Markdown self-check passed");
} finally {
  await vite.close();
}
