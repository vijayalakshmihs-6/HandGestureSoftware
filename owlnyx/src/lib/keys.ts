const KEY_NAMES: Record<string, string> = {
  ' ': 'space', ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', Escape: 'esc',
  Enter: 'enter', Tab: 'tab', Backspace: 'backspace', Delete: 'delete', Home: 'home', End: 'end',
  PageUp: 'page_up', PageDown: 'page_down', Insert: 'insert', PrintScreen: 'print_screen', CapsLock: 'caps_lock',
  MediaPlayPause: 'media_play_pause', MediaTrackNext: 'media_next', MediaTrackPrevious: 'media_previous',
  AudioVolumeMute: 'media_volume_mute', AudioVolumeUp: 'media_volume_up', AudioVolumeDown: 'media_volume_down',
};

/** A shortcut in the desktop app's notation, such as "ctrl+shift+s", from a key press. */
export function chordFromKey(event: Pick<KeyboardEvent, 'key' | 'ctrlKey' | 'shiftKey' | 'altKey' | 'metaKey'>): string | null {
  if (['Control', 'Shift', 'Alt', 'Meta', 'OS'].includes(event.key)) return null;
  const key = KEY_NAMES[event.key] ?? (/^F\d{1,2}$/.test(event.key) ? event.key.toLowerCase() : event.key.length === 1 ? event.key.toLowerCase() : null);
  if (!key) return null;
  return [event.ctrlKey && 'ctrl', event.shiftKey && 'shift', event.altKey && 'alt', event.metaKey && 'cmd', key].filter(Boolean).join('+');
}
