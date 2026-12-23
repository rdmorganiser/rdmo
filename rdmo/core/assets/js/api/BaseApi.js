import isUndefined from 'lodash/isUndefined'

import { getFilename } from '../utils/api'
import { baseUrl, csrfHeaderName, csrfToken } from '../utils/meta'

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
        [csrfHeaderName]: csrfToken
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
        [csrfHeaderName]: csrfToken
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
        [csrfHeaderName]: csrfToken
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

  static patch(url, data) {
    return fetch(baseUrl + url, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        [csrfHeaderName]: csrfToken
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
        [csrfHeaderName]: csrfToken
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
        [csrfHeaderName]: csrfToken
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

  static download(url, display = false) {
    if (display) {
      // displayed files are opened with their url in a new tab, so that they can be saved from the browser,
      // this needs to happen synchronously in the click handler, otherwise the tab is blocked as a pop-up
      const a = document.createElement('a')
      a.href = baseUrl + url
      a.target = '_blank'
      a.rel = 'noreferrer'
      a.click()
      return Promise.resolve()
    }

    let filename

    return fetch(baseUrl + url).catch(error => {
      throw new ApiError(error.message)
    }).then(response => {
      if (response.ok) {
        filename = getFilename(response.headers.get('Content-Disposition'))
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
      const objectUrl = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = objectUrl
      a.download = filename
      a.click()
      setTimeout(() => URL.revokeObjectURL(objectUrl), 0)
    })
  }

}

export default BaseApi
