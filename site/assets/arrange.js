/* Five multiplexer tilings per space: the opening one, then main-left, main-top, main-centre and uneven columns.
   All are written as content.js writes a tree: id, or [direction, first child's share, first, second]. */
window.Arrange = (function () {
  /* Items side by side ('right') or stacked ('down'), sized in proportion to their weights. */
  function line(dir, items, weights) {
    if (items.length === 1) return items[0];
    var total = weights ? weights.reduce(function (a, b) { return a + b; }, 0) : items.length;
    return [dir, (weights ? weights[0] : 1) / total, items[0], line(dir, items.slice(1), weights && weights.slice(1))];
  }
  function row(items, weights) { return line('right', items, weights); }
  function col(items, weights) { return line('down', items, weights); }

  /* ids dealt into groups of the given sizes, in order */
  function deal(ids, sizes) {
    var at = 0;
    return sizes.map(function (n) { var part = ids.slice(at, at + n); at += n; return part; });
  }
  /* n split into k nearly equal sizes, larger ones first */
  function even(n, k) {
    var out = [];
    for (var i = 0; i < k; i++) out.push(Math.floor(n / k) + (i < n % k ? 1 : 0));
    return out;
  }

  function mainLeft(hero, rest) {
    var k = rest.length > 6 ? 3 : 2, columns = deal(rest, even(rest.length, k)).map(function (c) { return col(c); });
    // with three side columns the hero gives up width so their titles stay readable
    return row([hero].concat(columns), [k === 3 ? 1.25 : 1.6].concat(columns.map(function () { return 1; })));
  }

  function mainTop(hero, rest) {
    var k = rest.length > 4 ? 2 : 1, rows = deal(rest, even(rest.length, k)).map(function (r) { return row(r); });
    return col([hero].concat(rows), [1.25].concat(rows.map(function () { return 1; })));
  }

  function mainCentre(hero, rest) {
    var below = rest[0], sides = deal(rest.slice(1), even(rest.length - 1, 2));
    return row([col(sides[0]), col([hero, below], [sides[0].length > 2 ? 2 : 1.4, 1]), col(sides[1])], [1, 1.6, 1]);
  }

  function steps(ids) {
    var sizes = { 5: [1, 2, 2], 6: [1, 2, 3], 8: [2, 3, 3] }[ids.length] || even(ids.length, 3);
    return row(deal(ids, sizes).map(function (c) { return col(c); }));
  }

  /* space: {tree, panes, heroes}; heroes name the pane that gets the big slot in each tiling */
  function all(space) {
    if (space.tilings) return space.tilings; // a space can bring its own five arrangements
    var ids = space.panes.map(function (p) { return p.id; }), heroes = space.heroes || ids;
    function lead(i) {
      var hero = heroes[i % heroes.length];
      return { hero: hero, rest: ids.filter(function (id) { return id !== hero; }) };
    }
    var a = lead(0), b = lead(1), c = lead(2), d = lead(3);
    return [space.tree, mainLeft(a.hero, a.rest), mainTop(b.hero, b.rest), mainCentre(c.hero, c.rest), steps([d.hero].concat(d.rest))];
  }

  return { all: all };
})();
