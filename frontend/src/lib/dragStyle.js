// How every drag-and-drop list looks: the thing being dragged fades, and the
// thing it would land on gets a dashed outline. Outline (not border) so the
// layout never shifts while dragging.
export const dropTarget = (color = 'var(--accent)') => ({ outline: `2px dashed ${color}`, outlineOffset: -2 });
export const dragging = { opacity: 0.4 };
export const dragStyle = ({ over, active, color } = {}) => ({
  ...(over ? dropTarget(color) : {}),
  ...(active ? dragging : {}),
});
