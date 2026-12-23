// **bold** and `code` in the texts of hardware/assembly, as HTML. Everything else is plain text.
export const inline = (text: string): string =>
  text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`(.+?)`/g, '<code>$1</code>');
