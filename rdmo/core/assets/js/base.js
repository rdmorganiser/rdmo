import { clearRdmoLocalStorage } from './utils/store'

if (document.currentScript?.id === 'rdmo-clear-storage') {
  try {
    clearRdmoLocalStorage()
  } finally {
    const redirect = document.getElementById('logout-redirect')
    if (redirect) {
      window.location.replace(redirect.href)
    }
  }
}
