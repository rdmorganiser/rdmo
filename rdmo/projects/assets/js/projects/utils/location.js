import { baseUrl } from 'rdmo/core/assets/js/utils/meta'

export const parseLocation = () => {
  const match = window.location.pathname.match(/\/projects\/imports(\/(?<importKey>[\w-]+))?[/]*$/)
  return {
    imports: Boolean(match),
    importKey: match?.groups?.importKey ?? null
  }
}

export const buildPath = ({ imports = false, importKey = null } = {}) => {
  if (importKey) {
    return `${baseUrl}/projects/imports/${importKey}/`
  } else if (imports) {
    return `${baseUrl}/projects/imports/`
  } else {
    return `${baseUrl}/projects/`
  }
}

export const updateLocation = (location) => {
  const pathname = buildPath(location)
  if (pathname != window.location.pathname) {
    history.pushState(null, null, pathname)
  }
}
