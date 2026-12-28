import { SettingsStore } from '../stores/SettingsStore';
import { backend } from './backend';

// Only the local live partner knows the short-lived Xiaohongshu navigation URL.
// A native form preserves the user gesture and follows the redirect in a new tab.
export function openSource(event: MouseEvent, title: string, query = '') {
  const anchor = (event.target as Element)?.closest<HTMLAnchorElement>('a[href]');
  const match = anchor?.href.match(/^https:\/\/(?:www\.)?xiaohongshu\.com\/explore\/([a-f0-9]{24})\/?$/);
  if (!match) return;
  if (event.button !== 0) return;
  event.preventDefault();
  event.stopPropagation();
  // Tiptap registers a mouseup opener on mousedown, before the normal click.
  if (event.type === 'mousedown') return;
  if (window.ipcRenderer?.invoke) {
    window.ipcRenderer.invoke('open-internship', {id: match[1], title, query}).then((error: string) => {
      if (error) window.alert(error);
    });
    return;
  }
  const form = document.createElement('form');
  form.action = SettingsStore().legacyLinks && location.origin === 'http://localhost:5173'
    ? 'http://127.0.0.1:18062/open'
    : backend + '/api/internships/open';
  form.method = 'POST';
  form.target = '_blank';
  form.rel = 'noopener';
  for (const [name, value] of Object.entries({id: match[1], title, query})) {
    const field = document.createElement('input');
    field.type = 'hidden';
    field.name = name;
    field.value = value.slice(0, 80);
    form.appendChild(field);
  }
  document.body.appendChild(form);
  form.submit();
  form.remove();
}

// Previously saved reports keep canonical URLs. Recover the title without
// changing editor content or triggering an autosave.
export function openArchivedSource(event: MouseEvent) {
  const anchor = (event.target as Element)?.closest('a');
  if (anchor?.textContent?.trim() !== '查看原帖') return;
  const heading = anchor.closest('p')?.previousElementSibling;
  const title = heading?.tagName === 'H2' ? heading.textContent || '' : '';
  const report = anchor.closest('.tiptap')?.querySelector('h1')?.textContent || '';
  const query = report.match(/^\d{2}月\d{2}日 · (.+ 实习)$/)?.[1];
  openSource(event, title, query);
}
