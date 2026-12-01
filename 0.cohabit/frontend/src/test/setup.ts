import { afterEach } from 'vitest'

// jsdom 未实现 scrollIntoView；CatalogCombobox 只把它当作可选的滚动增强。
if (typeof Element.prototype.scrollIntoView !== 'function') {
  Element.prototype.scrollIntoView = function scrollIntoView() {}
}

afterEach(() => {
  document.body.innerHTML = ''
})
