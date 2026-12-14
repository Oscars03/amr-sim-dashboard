// Small windows: the map fills the page and the side panel slides over its right
// side as a card (styles/responsive.css has the same numbers).
export const SLIDE_BELOW = 1000;

const MIN_FREE = 120; // px beside the card; with less, a shifted robot is cut off

/**
 * How far (px, negative is left) to move the view so that its middle is in the
 * middle of the part the open card leaves free.
 */
export function viewShift(pageWidth, barWidth, cardWidth) {
  const free = pageWidth - barWidth - Math.min(cardWidth, pageWidth - barWidth - 8);
  return free >= MIN_FREE ? (free - pageWidth) / 2 : 0;
}
