import Cookies from 'js-cookie'
import isUndefined from 'lodash/isUndefined'

import { getFilename } from '../utils/api'
import { baseUrl, csrfCookieName, csrfHeaderName, csrfTokenFromPage } from '../utils/meta'

export function getCsrfToken() {
  if (csrfCookieName) {
    return Cookies.get(csrfCookieName) ?? csrfTokenFromPage
  }
  return csrfTokenFromPage
}

// Explicit error types remain stable when constructor names are minified.
function ApiError(statusText, status) {
  this.errorType = 'ApiError'
  this.status = status
  this.statusText = statusText
  this.errors = {
    'api': isUndefined(status) ? [statusText] : [`${statusText} (${status})`]
  }
}

function ValidationError(errors) {
  this.errorType = 'ValidationError'
  this.errors = errors
}

function BadRequestError(statusText, status, errors) {
  this.errorType = 'BadRequestError'
  this.status = status
  this.statusText = statusText
  this.errors = errors
}

function NotFoundError(statusText, status, errors) {
  this.errorType = 'NotFoundError'
  this.status = status
  this.statusText = statusText
  this.errors = errors
}

class BaseApi {

  static get(url) {
    return fetch(baseUrl + url).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        return response.json()
      } else if (response.status === 400) {
        return response.json().then(errors => {
          throw new BadRequestError(response.statusText, response.status, errors)
        })
      } else if (response.status === 404) {
        return response.json().then(errors => {
          throw new NotFoundError(response.statusText, response.status, errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    })
  }

  static post(url, data) {
    return fetch(baseUrl + url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        [csrfHeaderName]: getCsrfToken()
      },
      body: JSON.stringify(data)
    }).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        if (response.status == 204) {
          return null
        } else {
          return response.json()
        }
      } else if (response.status == 400) {
        return response.json().then(errors => {
          throw new ValidationError(errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    })
  }

  static postFormData(url, formData) {
    return fetch(baseUrl + url, {
      method: 'POST',
      headers: {
        [csrfHeaderName]: getCsrfToken()
      },
      body: formData
    }).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        return response.json()
      } else if (response.status == 400) {
        return response.json().then(errors => {
          throw new ValidationError(errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    })
  }

  static put(url, data) {
    return fetch(baseUrl + url, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        [csrfHeaderName]: getCsrfToken()
      },
      body: JSON.stringify(data)
    }).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        return response.json()
      } else if (response.status == 400) {
        return response.json().then(errors => {
          throw new ValidationError(errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    })
  }

  static patch(url, data) {
    return fetch(baseUrl + url, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        [csrfHeaderName]: getCsrfToken()
      },
      body: JSON.stringify(data)
    }).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        return response.json()
      } else if (response.status == 400) {
        return response.json().then(errors => {
          throw new ValidationError(errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    })
  }

  static delete(url) {
    return fetch(baseUrl + url, {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json',
        [csrfHeaderName]: getCsrfToken()
      }
    }).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        return null
      } else if (response.status == 400) {
        return response.json().then(errors => {
          throw new ValidationError(errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    })
  }

  static upload(url, file) {
    var formData = new FormData()
    formData.append('file', file)

    return fetch(baseUrl + url, {
      method: 'POST',
      headers: {
        [csrfHeaderName]: getCsrfToken()
      },
      body: formData
    }).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        return response.json()
      } else if (response.status == 400) {
        return response.json().then(errors => {
          throw new ValidationError(errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    })
  }

  static download(url) {
    let filename
    let attachment

    return fetch(baseUrl + url).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        const contentDisposition = response.headers.get('Content-Disposition')
        filename = getFilename(contentDisposition)
        attachment = /^\s*attachment/i.test(contentDisposition ?? '')
        return response.blob()
      } else if (response.status === 400) {
        return response.json().then(errors => {
          throw new BadRequestError(response.statusText, response.status, errors)
        })
      } else if (response.status === 404) {
        return response.json().then(errors => {
          throw new NotFoundError(response.statusText, response.status, errors)
        })
      } else {
        throw new ApiError(response.statusText, response.status)
      }
    }).then((blob) => {
      // browsers download text files like text/csv instead of displaying them, use text/plain instead
      if (!attachment && /^text\/(?!html|plain|xml)/.test(blob.type)) {
        blob = new Blob([blob], { type: 'text/plain;charset=utf-8' })
      }

      const objectUrl = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = objectUrl
      if (attachment) {
        a.download = filename
      } else {
        a.target = '_blank'
        a.rel = 'noopener'
      }
      a.click()
      // the new tab needs the object url to still be valid when it loads
      setTimeout(() => URL.revokeObjectURL(objectUrl), attachment ? 0 : 60000)
    })
  }

}

export default BaseApi
