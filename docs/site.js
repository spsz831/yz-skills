const grid = document.querySelector('#grid');
const filters = document.querySelector('#filters');
const search = document.querySelector('#search');
const count = document.querySelector('#count');
const empty = document.querySelector('#empty');
let items = [];
let category = '全部';

function render() {
  const term = search.value.trim().toLowerCase();
  const selected = items.filter(item => (category === '全部' || item.category === category) &&
    `${item.name} ${item.description} ${item.example}`.toLowerCase().includes(term));
  count.textContent = `显示 ${selected.length} / ${items.length} 个 Skills`;
  empty.hidden = selected.length !== 0;
  grid.replaceChildren(...selected.map(item => {
    const card = document.createElement('a');
    card.className = 'card';
    card.href = `https://github.com/spsz831/yz-skills/tree/main/skills/${encodeURIComponent(item.name)}`;
    const top = document.createElement('div'); top.className = 'card-top';
    const label = document.createElement('span'); label.textContent = item.category;
    const kind = document.createElement('span'); kind.textContent = item.requirement;
    top.append(label, kind);
    const name = document.createElement('h3'); name.textContent = item.name;
    const description = document.createElement('p'); description.textContent = item.description;
    const example = document.createElement('p'); example.className = 'example'; example.textContent = `试试：${item.example}`;
    const bottom = document.createElement('div'); bottom.className = 'card-bottom';
    const action = document.createElement('span'); action.textContent = '查看使用方法';
    const arrow = document.createElement('span'); arrow.textContent = '↗';
    bottom.append(action, arrow); card.append(top, name, description, example, bottom);
    return card;
  }));
}

fetch('catalog.json').then(response => {
  if (!response.ok) throw new Error('目录加载失败');
  return response.json();
}).then(data => {
  items = data;
  ['全部', ...new Set(data.map(item => item.category))].forEach(label => {
    const button = document.createElement('button');
    button.type = 'button'; button.textContent = label; button.setAttribute('aria-pressed', String(label === category));
    button.addEventListener('click', () => {
      category = label;
      filters.querySelectorAll('button').forEach(el => el.setAttribute('aria-pressed', String(el === button)));
      render();
    });
    filters.append(button);
  });
  search.addEventListener('input', render);
  render();
}).catch(() => { count.textContent = '目录加载失败，请通过本地 HTTP 服务或 GitHub Pages 打开。'; });
