import { selectAll } from 'css-select';
import { textContent } from 'domutils';
import { parse } from 'parse5';
import { adapter } from 'parse5-htmlparser2-tree-adapter';

/**
 * Lê HTML como um browser (parse5) e devolve o texto de cada elemento que casa
 * com o seletor CSS, pela ordem do documento. Seletor inválido lança erro.
 *
 * Substitui o cheerio: a versão mais recente (1.2.0) prende css-what, domutils e
 * parse5 em versões com falhas de negação de serviço e parte se forem forçadas
 * por `overrides`. Só CSS: as extensões do jQuery (`:first`, `:eq(n)`) não existem.
 */
export function loadHtml(html: string): (selector: string) => string[] {
  const document = parse(html, { treeAdapter: adapter });
  return (selector) => selectAll(selector, document).map((element) => textContent(element));
}
