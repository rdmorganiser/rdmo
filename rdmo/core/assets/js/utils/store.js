import { removeFromStale } from '../actions/staleActions'

// bump this when the format of the data in the local storage changes
const STORE_VERSION = '2'

export const clearRdmoLocalStorage = () => {
  Object.keys(localStorage)
    .filter(key => key.startsWith('rdmo.'))
    .forEach(key => localStorage.removeItem(key))
}

export const checkStoreId = () => {
  const currentStoreId = document.querySelector('meta[name="store-id"]')?.content
  const localStoreId = localStorage.getItem('rdmo.storeid')
  const localStoreVersion = localStorage.getItem('rdmo.storeversion')

  if (localStoreId !== currentStoreId || localStoreVersion !== STORE_VERSION) {
    clearRdmoLocalStorage()
    if (currentStoreId) {
      localStorage.setItem('rdmo.storeid', currentStoreId)
      localStorage.setItem('rdmo.storeversion', STORE_VERSION)
    }
  }
}

export const configureStaleRefresh = (store, refreshers) => {
  window.addEventListener('pageshow', () => {
    store.getState().stale.items.forEach((item) => {
      const refresh = refreshers[item]

      if (refresh) {
        Promise.resolve()
          .then(refresh)
          .then(() => store.dispatch(removeFromStale(item)))
          .catch(() => {})
      }
    })
  })
}

export const configureLeaveWarning = (store, shouldWarn) => {
  window.addEventListener('beforeunload', (event) => {
    if (shouldWarn(store.getState())) {
      event.preventDefault()
      event.returnValue = ''  // needed for older browsers
    }
  })
}
