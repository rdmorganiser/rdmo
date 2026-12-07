import Cookies from 'js-cookie'

import { encodeParams } from 'rdmo/core/assets/js/utils/api'
import { baseUrl, csrfCookieName, csrfHeaderName } from 'rdmo/core/assets/js/utils/meta'

import BaseApi from 'rdmo/core/assets/js/api/BaseApi'

class ProjectsApi extends BaseApi {

  static fetchProjects(params) {
    const url = '/api/v1/projects/projects/?' + encodeParams(params)
    return this.get(url)
  }

  static fetchUserProjects(params) {
    const url = '/api/v1/projects/projects/user/?' + encodeParams(params)
    return this.get(url)
  }

  static createProject(data) {
    return this.post('/api/v1/projects/projects/', data)
  }

  static copyProject(id, data) {
    return this.post(`/api/v1/projects/projects/${id}/copy/`, data)
  }

  static fetchImports() {
    return this.get('/api/v1/projects/projects/imports/')
  }

  static uploadImport(file) {
    const formData = new FormData()
    formData.append('uploaded_file', file)
    return this.postFormData('/api/v1/projects/projects/imports/', formData)
  }

  static fetchImport(key) {
    return this.get(`/api/v1/projects/projects/imports/${key}/`)
  }

  static submitImport(key, formData) {
    return this.postFormData(`/api/v1/projects/projects/imports/${key}/`, formData)
  }

  static fetchInvites() {
    return this.get('/api/v1/projects/invites/user/')
  }

  static uploadProject(url, file) {
    var formData = new FormData()
    formData.append('method', 'upload_file')
    formData.append('uploaded_file', file)
    return fetch(baseUrl + url, {
      method: 'POST',
      headers: {
        [csrfHeaderName]: Cookies.get(csrfCookieName),
      },
      body: formData
    }).catch(error => {
      throw new Error(`API error: ${error.message}`)
    }).then(response => {
      if (response.ok) {
        if (response.url) {
          // open in new window:
          // window.open(response.url, '_blank')
          // open in same window:
          window.location.href = response.url
        } else {
          throw new Error('Response does not contain a URL')
        }
      } else if (response.status == 400) {
        return response.json().then(errors => {
          throw new Error(`Validation error: ${JSON.stringify(errors)}`)
        })
      } else {
        throw new Error(`API error: ${response.statusText} (${response.status})`)
      }
    })
  }

}

export default ProjectsApi
