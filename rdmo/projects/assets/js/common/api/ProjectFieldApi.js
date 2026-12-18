import BaseApi from 'rdmo/core/assets/js/api/BaseApi'

class ProjectFieldApi extends BaseApi {
  static fetchProjectFields() {
    return this.get('/api/v1/projects/projects/fields/')
  }
}

export default ProjectFieldApi
