import { clearLocalStorage } from './utils/localStorage'
import { isAuthenticated } from './utils/meta'

if (!isAuthenticated) {
  clearLocalStorage()
}
