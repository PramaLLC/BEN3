// Reused from green-screen-gpu-demo; keeps the same select API and visual behavior.
// 自定义下拉：把页面里的原生 <select> 换成统一风格的面板 + 浮层列表。
// 原生 select 仍保留在 DOM 里（只是视觉隐藏），value / change 事件照旧可用，
// 浮层挂在 body 上做 fixed 定位，不会被右侧面板的滚动容器裁掉。
const $ = id => document.getElementById(id);
const NATIVE_VALUE = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');
let openSelect = null;

function closeOpen() {
  if (!openSelect) return;
  openSelect.menu.hidden = true;
  openSelect.button.setAttribute('aria-expanded', 'false');
  openSelect.wrap.classList.remove('is-open');
  openSelect = null;
}
// 菜单自身滚动不算“页面滚动”，否则选中间项时刚定位好就自己关掉。
const insideOpenMenu = target =>
  !!openSelect?.menu && target instanceof Node && openSelect.menu.contains(target);

class CustomSelect {
  constructor(select) {
    this.select = select;
    this.wrap = document.createElement('div');
    this.wrap.className = 'cselect';
    select.parentNode.insertBefore(this.wrap, select);
    this.wrap.append(select);
    select.classList.add('cselect-source');
    select.setAttribute('aria-hidden', 'true');
    select.tabIndex = -1;
    this.button = document.createElement('button');
    this.button.type = 'button';
    this.button.className = 'cselect-button';
    this.button.setAttribute('aria-label', select.getAttribute('aria-label') || select.id);
    this.button.setAttribute('aria-haspopup', 'listbox');
    this.button.setAttribute('aria-expanded', 'false');
    this.label = document.createElement('span');
    this.label.className = 'cselect-label';
    this.button.append(this.label);
    this.wrap.append(this.button);
    this.menu = document.createElement('div');
    this.menu.id = `${select.id}-menu`;
    this.button.setAttribute('aria-controls', this.menu.id);
    this.menu.className = 'cselect-menu';
    this.menu.setAttribute('role', 'listbox');
    this.menu.hidden = true;
    document.body.append(this.menu);
    this.sync();
    this.button.addEventListener('click', event => {
      event.preventDefault();
      event.stopPropagation();
      if (this.menu.hidden) this.open(); else closeOpen();
    });
    this.button.addEventListener('keydown', event => this.onKeydown(event));
    this.menu.addEventListener('click', event => {
      const option = event.target.closest('.cselect-option');
      if (!option) return;
      event.stopPropagation();
      this.pick(Number(option.dataset.index));
    });
    // 代码里直接改 select.value 时同步按钮文案。
    const self = this;
    Object.defineProperty(select, 'value', {
      configurable: true,
      get() { return NATIVE_VALUE.get.call(select); },
      set(value) { NATIVE_VALUE.set.call(select, value); self.sync(); },
    });
    select.addEventListener('change', () => this.sync());
    // 原生 select 可能被代码直接禁用/启用（如蒙版开关），同步按钮状态。
    new MutationObserver(() => {
      this.sync();
      if (select.disabled) closeOpen();
    }).observe(select, { attributes: true, attributeFilter: ['disabled'] });
  }
  sync() {
    const option = this.select.options[this.select.selectedIndex];
    this.label.textContent = option ? option.textContent : '';
    this.button.disabled = this.select.disabled;
  }
  open() {
    closeOpen();
    const rect = this.button.getBoundingClientRect();
    this.menu.textContent = '';
    [...this.select.options].forEach((option, index) => {
      if (option.hidden) return;
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'cselect-option';
      item.dataset.index = index;
      item.setAttribute('role', 'option');
      item.setAttribute('aria-selected', String(index === this.select.selectedIndex));
      if (index === this.select.selectedIndex) item.classList.add('is-selected');
      item.textContent = option.textContent;
      this.menu.append(item);
    });
    this.menu.hidden = false;
    // 菜单按内容自然宽度展开（至少与按钮同宽），避免长选项被省略号截断；右侧留 8px 余量。
    const viewportRoom = Math.max(120, Math.round(window.innerWidth - rect.left - 8));
    Object.assign(this.menu.style, {
      left: `${Math.round(rect.left)}px`,
      top: '0px',
      width: 'auto',
      minWidth: `${Math.round(rect.width)}px`,
      maxWidth: `${viewportRoom}px`,
    });
    const height = this.menu.offsetHeight;
    const below = window.innerHeight - rect.bottom;
    const top = below < height + 8 && rect.top > height + 8 ? rect.top - height - 2 : rect.bottom + 2;
    this.menu.style.top = `${Math.round(top)}px`;
    this.button.setAttribute('aria-expanded', 'true');
    this.wrap.classList.add('is-open');
    openSelect = this;
    // 直接改菜单自身的 scrollTop：scrollIntoView 会滚动外层面板并触发关闭。
    const selected = this.menu.querySelector('.is-selected');
    if (selected) this.menu.scrollTop = Math.max(0,
      selected.offsetTop - this.menu.clientHeight / 2 + selected.offsetHeight / 2);
  }
  pick(index) {
    NATIVE_VALUE.set.call(this.select, this.select.options[index]?.value ?? '');
    this.sync();
    this.select.dispatchEvent(new Event('input', { bubbles: true }));
    this.select.dispatchEvent(new Event('change', { bubbles: true }));
    closeOpen();
    this.button.focus();
  }
  onKeydown(event) {
    if (event.key === 'Escape') { closeOpen(); return; }
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (this.menu.hidden) this.open(); else this.pick(this.select.selectedIndex);
      return;
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    if (this.menu.hidden) { this.open(); return; }
    const step = event.key === 'ArrowDown' ? 1 : -1;
    const count = this.select.options.length;
    this.pick((this.select.selectedIndex + step + count) % count);
    this.open();
  }
}

export function initCustomSelects(root = document) {
  for (const select of root.querySelectorAll('select')) {
    if (!select.classList.contains('cselect-source')) new CustomSelect(select);
  }
}

document.addEventListener('pointerdown', event => {
  if (!openSelect) return;
  if (openSelect.wrap.contains(event.target) || openSelect.menu.contains(event.target)) return;
  closeOpen();
}, true);
window.addEventListener('resize', closeOpen);
window.addEventListener('scroll', event => {
  if (insideOpenMenu(event.target)) return;
  closeOpen();
}, true);
