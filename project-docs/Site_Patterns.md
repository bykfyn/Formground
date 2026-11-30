# Formground site patterns

One page of rules so the same thing looks and behaves the same everywhere,
whichever page a visitor is on. **Check this before building or changing a
layout, and update it in the same change when a pattern changes.**

Drafted 2026-10-04 from what the code already does (home `frontend/index.html`,
the generators in `scraper/generate_*.py`). Where the pages disagreed, the
pattern below is the one chosen; the note says which pages were brought in line.

## 0. URL structure and navigation

Each nav item owns a URL namespace; a name never means two different pages.

```
/work.html                 search + the "browse by type" menu (four chips: Houses / Furniture / Lighting / Objects)
/work/<category>.html      furniture | lighting | objects - the types as photo tiles
/work/<type>.html          the full catalogue of one type; pages -2, -3 ... (flat: group is a breadcrumb)
/work/houses.html          every house (60 per page); /work/houses-<country>.html houses standing in that country (8+)
/edits.html                hub;  /edits/<slug>.html  the curated Edits
/brands/ /architects/ /designers/    unchanged
```

- One taxonomy (`scraper/work_menu.py`: categories -> groups -> types) feeds the menu, the
  category pages, breadcrumbs and the sitemap. To add a type: add it to `BROWSE_CATEGORIES`
  (generate_browse_pages.py) in a group that `TAXONOMY` lists.
- Type URLs stay flat so regrouping never breaks a link.
- Chairs have sub-type pages (dining, armchairs, side, garden and outdoor, folding and stacking, office and
  desk). A chair whose only tag is generic gets its sub-type from its NAME (`_refine_chair_subtype` in
  scrape.py; `backfill_chair_subtypes.py` for existing rows); chairs the name cannot place are labelled
  from the photo by Haiku (`classify_chairs_vision.py`, confident labels only, results kept in
  data/chair_vision_labels.json). A sub-type needs about 25+ products to get a page; rocking chairs
  (14) stay a tag only.
- Tables work the same way (`classify_tables_vision.py`, labels in data/table_vision_labels.json): only labels
  at 0.9+ from Haiku are applied, then a second pass (Sonnet) re-labels the unsure ones and applies those at 0.9+
  or at 0.75+ when it agrees with Haiku (hand-checked, about nine in ten right); the rest stay in the generic
  Tables bucket. Bedside, Outdoor and Bar Tables got pages.
- Menu: four category chips under the search bar, Houses first to mirror the home page bento
  (Houses left, then Furniture, Lighting, Objects). The panel's title ("Furniture →") is the link up to the category page, plain text on the category's own page. Each opens a panel of groups and types as
  plain links to the static pages (fast, indexable, shareable): one click to any category, no
  single "Browse" chip or tabs (decided 2026-10-04: four chips mirror the home page and save a
  click).
  When the Work page opens on a random selection (no query), "Surprise me" is shown active - a dark filled pill
  with a "random selection - click to reshuffle" tooltip - so the visitor knows what they are looking at and that
  the same button reshuffles it; it is plain again on a typed search.
  "Surprise me" is the fifth chip, after Objects (an action, not a category; shuffle icon), so the
  search box only searches. On phones the chip row is a swipeable one-row slider that bleeds to
  the screen edges (the next chip peeks, the right edge fades, the current category's chip is
  scrolled into view). Left-aligned under the intro on type and category pages. Chips follow the form-chip
  family below. The chip of the category you are in is shown selected (darker text and border);
  its panel stays closed so the products remain above the fold (ad landing pages).
- Houses are a category of Work like the others (a house is an architect's product): home tile ->
  /work/houses.html, a Houses column in the menu, country pages, and each house card links to the
  architect's own project page and names the practice. Country = where the house STANDS: the
  country its location text names ("Aarhus, Denmark" - 12 houses stand outside their architect's
  home country), else the architect's own country. Country pages say "Houses in Sweden" and list
  their practices (with house counts) as links to the architect pages.
- Houses pages are type pages like any other (2026-10-04): the listing template, the standard product card (square photo, house
  name, the practice as the "maker", "location · year" on the detail line, the share button - exactly what a Work search for
  "house" returns), 60 a page with See more, the chips with Houses selected, then "Architects ->" (the practices on the page,
  each linking to its architect page) and "Houses ->" (every country, the current one marked). Each house links to the
  architect's own project page. The landscape 4:3 card and the left-hand breadcrumb were retired.
- Moved pages leave a redirect stub at the old address (`scraper/redirects.py`; GitHub Pages
  cannot send a 301): old /browse/*, /floor-lamps.html, the top-level Edit slugs and the
  retired category pages all redirect. The sitemap lists only real pages, and no live page
  links to an old address (`tests/test_work_structure.py` enforces all three).
- Moved 2026-10-04 from /browse/ and the site root, before ads started, so no paid or
  inbound traffic had to be carried over.

### Maker pages are paged too (2026-10-04)

A maker page holds 60 cards (`BRAND_CARDS_PER_PAGE`), then `/brands/<slug>-2.html`, `-3.html` ... with the same See more
behaviour as the type pages (shared `listing.js`, `generate_brand_pages.listing_controls_html`): See more is the only
visible way on with JavaScript, the numbered pager stays in the HTML, page 2+ gets "Earlier results", the address follows
the batches. "New from X" and its "All of X" heading are page 1 only. A maker with 60 or fewer pieces is one page.
Before this the biggest maker page was 1.9 MB (Serax, 2,757 cards); now no page is over 100 KB.

### Maker and designer pages: one line of facts, "A selection", the rest behind a button (2026-11-25)

Under the name, the facts block is one line: City, Type (left out when it only repeats Maker / Publisher / Designer), Founded,
Made to order; designers (no tags) also get the country. Website and Products are not repeated (Visit site and the text say
it). Tags are links: Furniture / Lighting / Objects go to the type page, Ceramics to `/work.html?q=ceramics`, the country to
`/work.html?q=from+<country>`. A page with more than 12 pieces shows, in this order: text, (curated note), "New from X"
(when there is something new), "A selection" (12 on desktop, the first 6 on phones; `scraper/brand_selection.py`, one piece per
category in turn), "Show all N pieces", then the full list (page 1's 60 cards, See more, pager), then "Designers who work
with X" / "Makers like X" / Where to buy. The designers show as maker cards (since 2026-11-27, chips before): a photo of a
piece the designer made for this maker, the name, and the piece count only (no country); six shown, the rest behind
"and N more". The full list is in the HTML; CSS folds it only while `html.explore-js` is set. Pieces named in the profile text
link to their card (scroll and highlight; unfolds the list when needed). Pages with 12 pieces or fewer show everything as before.
Designer pages use the same layout; a `?brand=` link unfolds the list so the brand chips act on it. Code: `explore_layout()` in
`generate_brand_pages.py`, `meta_line_html()` in `creator_texts.py`, "in-selection" handling in `listing.js`.

### Category pages (/work/furniture|lighting|objects.html)

Same header block as a type page (nav with Work current, Work-style search box, the four chips with the
current category selected, centred title, one results line ending in "Themed Edits ->"), then the types
as photo tiles grouped by section. Built by `render_category_page`; styles shared with the type pages.

### Listing template (type pages) - ALL types, 2026-10-04 (piloted on Table Lamps)

A type page must look like the Work page showing one type, not like a different kind of page. It is
built from the Work page's own pieces: the nav with Work current, the same search box (submitting
goes to /work.html?q=..., "Surprise me" to /work.html), the four chips (the current category's chip
selected), a centred title and, only when an Edit covers the type, one small "Themed Edit: <Edit> ->" line (always call these Edits / Themed Edits,
never "curated selection"; there is no count / "listed in full" / page-of-N results line any more, 2026-10-04),
the same cards with the share button, a pager, then "Makers" (top 40 with counts, each linking to the
maker's page) and "More in <category>" siblings.

Page size follows Lighthouse's ~1,400-DOM-element limit and Baymard's 24-72 items per page: 60 cards
per page (divides every column count 6/4/3/2, so no ragged row; ~1,000 elements where 300 made
~3,400), a "See more" link that loads the next 60 in place (a real link to the next numbered page
without JavaScript, `frontend/listing.js`) and a compact pager "1 2 ... 13 Next". Every numbered page
stays a crawlable URL with its own canonical. Click tracking is delegated, so appended cards count.
**One visible control (2026-10-04):** with JavaScript, "See more" is the only way on - the numbered pager is hidden
(page numbers mean nothing here, results are never ranked), the address follows the last batch loaded (reload or a
shared link lands there), the count reads "Showing 121-180 of 587", and a visitor who lands on page 2+ gets an
"Earlier results" link. Without JavaScript the pager shows and See more is a plain link.

Styles come from ONE shared file,
`frontend/work-results.css`, linked by both /work.html and the listing pages - edit it there, never
in either page. Every type page uses this template (rolled out 2026-10-04 after the Table Lamps pilot
was approved; the old 300-card renderer is deleted, so type page numbers grew: Chairs 6 -> 28 pages
of 60). The Houses pages still use their own template (landscape 4:3 cards) and could move onto this
one later.

### New (2026-10-04)

Not a chip. A **category-level** entry - Furniture / New, Lighting / New, Objects / New - not under any group (not
under Seating): its own row above the groups in the category's dropdown, its own tile above the groups on the
category page (a photo of its newest piece), first in the "<Category> ->" list at the foot of the type pages. It
opens `/work/new-<category>.html`: a standard listing page (Work cards, 60 a page, See more, pager), cards spread
across makers, and **at most 10 pieces per maker** in each view (`NEW_PER_MAKER_CEILING`, newest first) so the
established makers' big collections cannot fill it (uncapped, Ferm Living + Mater + Serax were 42%). No per-group version. Houses have no New (a project year, not a release date; revisit). 
`/work/new.html` is a small hub (three tiles) that the home page's "New" heading links to; `/new.html` is a stub.

**What "New" means: new from the maker** (`query_engine.is_new_piece`, used by these pages, the Work search's "new"
keyword and each brand page's "New from X"): the piece's own date (`products.released_at`: Shopify
created/published, WordPress post date) is within 90 days; or, for a maker whose platform exposes no date, we first
saw it more than a week after our first scan of that maker. A maker whose earliest date is under a year old is
treated as undated (a rebuilt store would make its whole catalog look new). Makers with no date are therefore
under-represented until their pieces start appearing after our first scan. 860 pieces qualify; with the
per-maker ceiling the typed views hold Furniture 107, Lighting 55, Objects 102 (the rest wait for classification).
**"Recently added"** (when our scraper first saw a piece - mostly whole catalogs on onboarding day) was a stopgap
name for a few hours on 2026-10-04 and is gone from the site; `first_seen` is still stored.
The home page's New shelf is hand-picked from pieces this definition counts as new (plus one recent house).

### Hidden sections (2026-10-04)

`scraper/site_sections.py` is the one switch for hiding a section that is thin, narrow or not yet representative while
the traffic test runs: a hidden section is not shown, nothing links to it, and the data and generator stay (un-hide by
deleting its line and regenerating). Hidden now: **craftspeople** (the For Creators chip and panel, 20 firms) and
**promotions** (the Marketplace's Promotions tab and banner, the brand-page "live promotion" callouts and the stockist
badges - 10 entries; the same switch as `PROMOTIONS_ENABLED`). The **Marketplace page itself (stockists) stays live**,
linked from the footer only; the header is Work, Creators, Edits. (The whole Marketplace page was hidden for a few hours
on 2026-10-04 as an audit call, then restored: the ask was Promotions only.)
Audited and left live: Edits (9), Houses (426, 13 countries), Architects (43 firms), Designers (228, all with 4+ pieces),
the type pages (all 25+ pieces), makers (198), Marketplace stockists (117 cards). Watch list: three maker pages with 1-2
pieces. The Creators page's three counts are rewritten from the real page lists on every build.

### Social previews (2026-10-04)

Every page that is not a maker page announces one default preview picture, `/og-default.png` (1200x630: the wordmark on the
site's off-white), with `twitter:card` = summary_large_image - replacing the small favicon the pages used before and filling the
~280 pages that had none. Deliberately NOT a maker's or designer's photo (a preview makes the social platform fetch and show the
image under our link, which the "photos stay on the maker's server" rule is meant to avoid). Open question: maker pages still use
the maker's hero photo as their preview (579 pages incl. numbered ones) - see the notes from 2026-10-04.

## 1. Banners (the wide photo with one featured product)

Used on: the home page's category sections, the Edits hub (individual Edit pages are simple for now, see below).

- **Title row ABOVE the photo.** The edit/section name on the left, a "See the
  edit →" / "See all →" link on the right (internal link).
- **Clean photo.** 2:1 frame (4:3 on phones), 0.5px border, no text laid over it.
- **Caption BELOW the photo:** the product name, then the maker underneath (2026-10-17: set like every other tier's tile name, 14px / weight 500, the maker 12px muted; the earlier 24px bold read too large on a phone)
  (smaller, secondary colour). Photo and caption both link to the maker's own
  site, new tab.
- Hierarchy: the edit/section title is primary, the product and maker are secondary.
- Never overlay text on a featured-product banner photo. (The Edits hub did, a leftover from
  Promotions; changed 2026-10-04. The Promotions overlay style is retired.)

### Page masthead (the one exception to "no text on a banner photo")

A masthead is the photo that IS a page's header, not a featured-product banner. Used
on the Edits hub (chosen 2026-10-04 over the classic title-row layout and over
white/sentence-case variants): the page title ("EDITS", Archivo 700 uppercase, 60px)
and the preamble sit on the photo in near-black, over the plain wall at the top; **no
overlay or shading on the photo**; a small light credit pill (bottom right) names and
links the pictured product's maker. It only works on a photo with a plain area to
hold the text - for a dark photo set `HUB_MASTHEAD_TEXT = "light"`, and never add a
scrim to rescue a busy photo; pick another photo. `HUB_LAYOUT = "classic"` restores
the title-row-above banner.

Edit pages (individual): SIMPLE for now (2026-10-04) - the layout of the Ceiling Lamps Edit on all nine: "Edits"
kicker, title, intro, then the grid; no banner photo, carousel or masthead. `EDIT_PAGE_BANNER` in
generate_themed_edit_pages.py brings the banner back; the hero picks stay in THEMES. The title-on-photo masthead was
tried on Two Seater Sofas and decided against for Edit pages - it stays on the Edits hub only (no rollout planned). With no banner, no product is held out of the grid. The hub
page keeps its masthead. The grid uses the Work page's own card (photo with share button, name, maker) in its `results-grid`
and stylesheet (`work-results.css`), like every type page - one product card design site-wide.

Edits hub grid (2026-10-11): every Edit is the same tile, 2 columns wide of the 6-column grid (3 across, 2 on the 4-column tier,
one full-width 4:3 tile on phones). It follows the home page's own row pattern: the title above the photo (14px / 600) with the kind
on the right in muted grey (Maker / Designer / Architect, or Furniture / Lighting / Ceramics / Objects), then a clean square photo with
nothing laid over it and no shading. On desktop, hovering the photo shows a small light credit pill (the pictured item and its maker,
linked to the maker's own site); on phones and touch screens the pill is not shown. It replaced the earlier title-on-photo tile with a grey
top gradient (2026-10-04 to 2026-10-11), which looked less crisp than the rest of the site. The home page hero bento (section 2) keeps its
white title on the photo: it is a deliberate hero collage, with no shading at rest.

## 2. Tiles (the home page bento, the Edits hub's featured edit)

- The photo fills the tile; the category/edit title sits top-left on it
  (Archivo 700, white, soft dark scrim so it reads on light photos).
- Hover reveals the pictured product, its maker and a "Visit site" pill.
  On touch screens and under 760px those are always visible.
- The tile itself links to the category/edit; the pill links to the maker.

## 3. Product cards (grids)

- Square image, name (13px, 500), maker (12px, muted). No price on the card.
- Grids are a **fixed** column count, never auto-fit: 6 across, 4 under 960px,
  2 under 640px (gaps 20px, 16px on phones).
- Every card links straight to the maker's own site; nothing is sold or held on Formground.
- The share button (bottom-right of the photo; native share sheet or copy text + link) is on every card of the Work page, the
  type pages, the Edit pages and the maker pages. Its styles live once in `work-results.css` (SHARE-BTN markers) and are
  embedded in PAGE_CSS; behaviour is `share.js`. Maker pages show "Where to buy" from two stockists up, as pills that go straight to the
  stockist's site. Above eight, six show (one per country in turn, the countries with most stockists first) and the rest sit
  behind "and N more", by country then name.

## 4. Photos

- Ask the maker's server for the size the photo is shown at
  (`scraper/image_sizes.py`: CARD 500, TILE 1000, HERO 1600; the same rules are in
  `frontend/search.js`). Hosts without a verified resize rule are left alone.
- Show the whole photo (on its own edge colour) when it is clearly off-square on a
  flat background (`scraper/image_fit.py`); cropped photos need a different image,
  not a different crop.
- A product in a banner is **not repeated** in that page's grid; the grid backfills,
  and the piece count includes the banner product (13 on an edit with a banner).
- Images are always hotlinked and credited; a maker whose images cannot be loaded
  from our pages is excluded, never worked around.

## 5. Chips

Three families, each with ONE height, shape and weight. A new chip copies one of
them; it does not invent a fourth. (Aligned 2026-10-04: "Surprise me" was
squarer than the other form chips, the search-bar chip was bolder than the filter
chips, and the "N finishes" badge was shorter than the brand tags.)

| Family | Used for | Height | Text | Shape |
|---|---|---|---|---|
| Form chip | the scope chip inside a search bar ("Edits", "Makers"), tier filters, "Surprise me" | 32px | 13px, weight 500 | full pill (999px) |
| Photo pill | "Visit site" on tiles, the photo credit on the Edits masthead | 27px | 11px, weight 600 | full pill, glass background (light or dark to suit the photo) |
| Small label | brand-page tags (Lighting, Objects, country), the "N finishes" badge | 23px | 11px | 10px corners; the tag is outlined, the badge filled (both carry a 0.5px border so the box is identical) |

- Link chips: the Creators page's phone-only jump chips (Architects / Designers / Makers, 2026-10-17) reuse the Work menu's `work-menu-act` style, so they are the same Form chip (32px). Measured 2026-10-17: every visible form chip is 32px / 13px / 500 / pill. `.filter-chip` (tier filters, hidden everywhere now) is about 31px (padding only, no height): give it `height: 32px` the day it is shown again; not changed now because it sits in the shared page CSS and would rewrite every brand page for no visible change.
- Search bars: 60px tall with a chip, 57px on the home page (no chip); 900px wide, centred,
  on every page including Edits (decided 2026-10-04: it stays 900px rather than matching the
  1160px banner/grid edges, so it is the same everywhere).

## 5b. Icons and performance rules

- Icons are `<i class="ti ti-NAME">` drawn from `frontend/icons.css` (inline SVG masks, no
  font download; the Tabler icon font was 450KB per page for 13 icons). To add one: add the
  Tabler name to `ICONS` in `scraper/build_icon_css.py` and run it - never link an icon font.
  `tests/test_icons.py` fails if an icon class is used but not drawn.
- Shared assets are linked with a content hash (`/icons.css?v=...`, `scraper/site_assets.py`)
  so browsers never keep a stale copy next to new pages.
- No layout shift: a page that fills in after loading must not move what is already visible
  (the Work page keeps its footer invisible until results arrive - `finishLoading()` in
  `search.js`; CLS 0.124 -> 0).
- Photos are requested at card size (section 4); a new image host needs a verified rule in
  `scraper/image_sizes.py` and `search.js`.
- Image host audit (2026-10-04, `scraper/audit_image_hosts.py` re-runs it): 65% of the catalog's photos are on hosts with a
  verified resize rule (Shopify, Squarespace, Fogia, DatoCMS, Contentful, plus HAY, Gubi's image server, Sanity and Wix, added
  after real-image checks). The rest are on ~70 makers' own servers; most already serve small files (median 10-160 KB, 300-900px
  wide) and every card photo loads lazily, so they are left alone. The heavy ones with NO usable resize form: Bla Station
  (213 photos, ~1.5 MB each), Joris Poggioli (74, ~460 KB), Tecta (62, ~300 KB), Galerie Kreo and Ligne Roset (2,000 px but only
  ~140-160 KB each) and a few house hosts (herbstarchitects.co.nz, putinja, tat-o, arba, pattersons, Webflow: 400-950 KB).
  A resizing proxy (e.g. Cloudflare Image Resizing once the domains move to Cloudflare) would fix them, but it fetches and
  re-serves the maker's photo, which the "always hotlinked, never copied" rule above rules out unless that rule is changed.

## 6. Type and spacing

- Page title: Archivo 700. Edits hub 60px uppercase on the masthead photo (44px in the "classic" layout, see HUB_LAYOUT in generate_edits_page.py), Edit page 36px.
- Banner/section title: Archivo 700 (hub 26px, home group rows are the smaller 14px label style).
- Card text 12-13px; secondary text uses `--text-secondary` / `--text-muted`.
- Breakpoints used everywhere: 959px (4-column grids), 760px (tiles show details,
  stacked layouts), 639px (2-column grids).
- Header nav (every page): Work · Creators · Edits. For Creators lives in the footer only (2026-10-04: it is not for the
  audience the ads target, and a shorter header is less to parse).

## 7. Links and tracking

- Product and photo links go to the maker's own site (`target="_blank"`,
  `rel="noopener noreferrer"`). Titles, "See the edit →" and tiles go to our own pages.
- A new page type gets click tracking by inheriting `fg-track.js`; do not add a separate tracker.

## 8. Before you change a layout

1. Find the other places that show the same thing (grep the class names across
   `frontend/` and `scraper/generate_*.py`) and change them together.
2. Mock it up and check desktop and phone width before pushing a visual change.
3. Update this page.


## Buying guides (mockup 2026-10-06, not live until approved)
- Hub `/guides.html` ("Buying guides", grouped Furniture / Lighting / Objects, plain list like the Edits hub but without photos) and one page per guide `/guides/<type-slug>.html`. Content lives in `scraper/guides_content.py`; rendered by `scraper/generate_guides_pages.py`, which runs after `generate_edits_page.py` in the chain (it appends to the sitemap).
- Type pages for types that have a guide (page 1 only) get a short preamble under the title (counts from the catalog) and an "About <type>" block below the grid with three teaser bullets and a link to the full guide. Pages 2+ and other types are unchanged.
- Guides are general guidance only: no maker claims, no sustainability labels or ratings. Figures are marked as rules of thumb. Sources are explainers (not endorsements); only links that loaded when checked. Re-check them on a schedule.
- Footer: "Guides" sits between Edits and Privacy on every page (SITE_FOOTER_HTML plus the hand-written pages; a test checks all pages). Header stays Work / Creators / Edits until there are at least ten guides.

## Building the site (2026-10-06)
- `python3 scraper/build_site.py` runs every generator in the right order, then stamps the asset versions and writes honest sitemap `lastmod` dates (`scraper/sitemap_lastmod.py`, record in `data/sitemap_lastmod.json`). The scrape and check-links workflows call it; do not list generators by hand elsewhere. After editing a hand-written page in `frontend/`, copy it to `docs/` yourself (the build does not).
- `lastmod` = the date a page's content really changed (versioned asset links ignored). The first build after this change dated every URL that day; from then on only changed pages move.

## Photos in 4:3 frames (2026-10-11)
- The Creators tiles, the "In profile" cards and Edit heroes crop a photo to fill a 4:3 frame (`object-fit: cover`). A photo that is not close to 4:3 (portrait, or a wide 1.6 product shot) loses legs, edges or the top of the piece.
- **Rule:** pick photos where the subject sits fully inside a centred 4:3 crop. If a good photo does not, show it whole on its own background: for an "In profile" card set `"card_bg": "<colour>"` on the entry's `edit` block in `data/creator_texts.json`; for a hand-set tile, set `object-fit: contain` and the same background colour on `.group-photo`.
- **Check:** run `python3 scraper/check_image_fit.py` after adding or changing a hero (or pass image URLs). It lists photos that would be clipped, with the colour to use, and photos on busy backgrounds to look at by eye. The same script's output is the review step before pushing a new profile Edit.

## Pieces from a designer's own site ("Further work") — what gets in (2026-10-12)
Shown only on the designer's page, never in Work or search. A piece is left out when (1) its photo shows a product or category we don't cover
(appliances, electronics, watches, eyewear, bags and shoes, bathroom fittings, tiles, cutlery and cookware, drinks) or (2) a person is the
subject of the photo (rights: an identifiable or well-known person is not worth the risk; a cropped hand or torso holding the product is fine).
Exclusions, with the reason, live in data/designer_piece_exclusions.json. Review new pieces on a contact sheet before showing them.

## Look boards (2026-10-14): Edits made of pieces from different makers
A "Look" Edit (data/looks.json, scraper/generate_look_pages.py, e.g. Warm minimal / Nordic noir living room) is a hand-picked room, not a
query result. Layout: title and intro, then a board, then every piece as the standard product card with its role above it.
- Board: 12-column grid, 8px gaps and 8px padding, every piece in its own box, boxes fill edge to edge (photo cropped to the box; a photo
  that must show whole takes its own edge colour). Row heights are fractions (aspect 996/608), so crops are the same at any width.
- Top row: one large anchor piece (6 columns), then two equal-height portrait pieces (3 columns each). Bottom row: equal 3-column boxes;
  two small objects may share a box stacked (jug over mirror). Each look can vary its tile areas; the gaps, boxes and card row do not.
- A pick whose page is gone is left out and the rest of its row share the space, so the board has no hole. That is a stopgap:
  `scraper/check_edit_picks.py` lists every hand-picked piece that is gone (all Edit kinds), and every flagged card an
  automatically filled themed Edit shows, with possible replacements; the daily link check keeps the GitHub issue "Edit
  pieces to replace" in step with it.
- The photos are the makers' originals, never recoloured. No type chips on the board (the cards carry labels and links); each tile links to the maker.
- Hub tile: one clean photo of one piece (not the board), credited on hover like every other tile; label = kind of room.
- A photo with a person as its subject, or a product we do not cover, is not used (same rule as designer pages).
