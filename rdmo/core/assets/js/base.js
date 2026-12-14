import { clearLocalStorage } from './utils/localStorage'

if (document.querySelector('meta[name="user-id"]')?.content === 'null') {
  clearLocalStorage()
}
