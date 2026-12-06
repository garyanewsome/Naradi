export const TODO_COLOR = '#b46bff';

export const BOARD_COLOR = '#3bffa0';

export const HABIT_COLOR = '#ff4fc0';

export const CHORE_COLOR = '#8c9eff';

// Other views (which stay mounted) refresh themselves on this.
export function announceChange() {
  window.dispatchEvent(new Event('naradi:data-changed'));
}
