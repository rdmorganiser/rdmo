import { isEmpty, isNil } from 'lodash'

import { encodeParams } from 'rdmo/core/assets/js/utils/api'

import BaseApi from 'rdmo/core/assets/js/api/BaseApi'

export default class ProjectApi extends BaseApi {

  static fetchProject(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/`)
  }

  static fetchProjectVisibility(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/visibility/`)
  }

  static fetchProjectHierarchy(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/hierarchy/`)
  }

  static fetchProjectSnapshots(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/snapshots/`)
  }

  static fetchProjectIssues(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/issues/`)
  }

  static updateProjectIssue(projectId, issueId, data) {
    return this.put(`/api/v1/projects/projects/${projectId}/issues/${issueId}/`, data)
  }

  static fetchProjectIssueSendContent(projectId, issueId) {
    return this.get(`/api/v1/projects/projects/${projectId}/issues/${issueId}/send-content/`)
  }

  static fetchProjectMemberships(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/memberships/`)
  }

  static fetchProjectMembershipHierarchy(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/memberships/hierarchy/`)
  }

  static fetchProjectInvites(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/invites/`)
  }

  static fetchProjectNavigation(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/navigation/`)
  }

  static fetchProjectProgress(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/progress/`)
  }

  static fetchProjects(params) {
    return this.get(`/api/v1/projects/projects/?${encodeParams(params)}`)
  }

  static fetchProjectsIndex(params) {
    return this.get(`/api/v1/projects/projects/index/?${encodeParams(params)}`)
  }

  static updateProject(projectId, data) {
    return this.put(`/api/v1/projects/projects/${projectId}/`, data)
  }

  static updateProjectVisibility(projectId, data) {
    return this.postFormData(`/api/v1/projects/projects/${projectId}/visibility/`, data)
  }

  static updateProjectProgress(projectId) {
    return this.post(`/api/v1/projects/projects/${projectId}/progress/`)
  }

  static deleteProject(projectId) {
    return this.delete(`/api/v1/projects/projects/${projectId}/`)
  }

  static deleteProjectVisibility(projectId) {
    return this.delete(`/api/v1/projects/projects/${projectId}/visibility/`)
  }

  static createMember(projectId, data) {
    return this.post(`/api/v1/projects/projects/${projectId}/memberships/`, data)
  }

  static updateMember(projectId, membershipId, data) {
    return this.put(`/api/v1/projects/projects/${projectId}/memberships/${membershipId}/`, data)
  }

  static deleteMember(projectId, membershipId) {
    return this.delete(`/api/v1/projects/projects/${projectId}/memberships/${membershipId}/`)
  }

  static leaveProject(projectId) {
    return this.delete(`/api/v1/projects/projects/${projectId}/memberships/leave/`)
  }

  static sendInvite(projectId, data) {
    return this.post(`/api/v1/projects/projects/${projectId}/invites/`, data)
  }

  static updateInvite(projectId, inviteId, data) {
    return this.put(`/api/v1/projects/projects/${projectId}/invites/${inviteId}/`, data)
  }

  static deleteInvite(projectId, inviteId) {
    return this.delete(`/api/v1/projects/projects/${projectId}/invites/${inviteId}/`)
  }

  static createSnapshot(projectId, data) {
    return this.post(`/api/v1/projects/projects/${projectId}/snapshots/`, data)
  }

  static updateSnapshot(projectId, snapshotId, data) {
    return this.put(`/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/`, data)
  }

  static deleteSnapshot(projectId, snapshotId) {
    return this.delete(`/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/`)
  }

  static rollbackSnapshot(projectId, snapshotId) {
    return this.post(`/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/rollback/`)
  }

  static fetchProjectAnswers(projectId, snapshotId, params = {}) {
    const query = encodeParams(params)

    if (isNil(snapshotId)) {
      return this.get(`/api/v1/projects/projects/${projectId}/answers/?${query}`)
    } else {
      return this.get(`/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/answers/?${query}`)
    }
  }

  static downloadProjectAnswers(projectId, snapshotId, format, params = {}, display = false) {
    const query = encodeParams(params)

    if (isNil(snapshotId)) {
      return this.download(`/api/v1/projects/projects/${projectId}/answers/export/${format}/?${query}`, display)
    } else {
      return this.download(
        `/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/answers/export/${format}/?${query}`, display
      )
    }
  }

  static fetchProjectQuestions(projectId, params = {}) {
    const query = encodeParams(params)

    return this.get(`/api/v1/projects/projects/${projectId}/questions/?${query}`)
  }

  static downloadProjectQuestions(projectId, format, params = {}, display = false) {
    const query = encodeParams(params)

    return this.download(`/api/v1/projects/projects/${projectId}/questions/export/${format}/?${query}`, display)
  }

  static fetchProjectViews(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/views/`)
  }

  static fetchProjectView(projectId, snapshotId, viewId) {
    if (isNil(snapshotId)) {
      return this.get(`/api/v1/projects/projects/${projectId}/views/${viewId}/`)
    } else {
      return this.get(`/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/views/${viewId}/`)
    }
  }

  static downloadProjectView(projectId, snapshotId, viewId, format, display = false) {
    if (isNil(snapshotId)) {
      return this.download(`/api/v1/projects/projects/${projectId}/views/${viewId}/export/${format}/`, display)
    } else {
      return this.download(
        `/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/views/${viewId}/export/${format}/`, display
      )
    }
  }

  static fetchProjectFiles(projectId, snapshotId) {
    if (isNil(snapshotId)) {
      return this.get(`/api/v1/projects/projects/${projectId}/files/`)
    } else {
      return this.get(`/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/files/`)
    }
  }

  static fetchExports(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/exports/`)
  }

  static fetchProjectExport(projectId, key, snapshotId, params = {}) {
    const query = isEmpty(params) ? '' : `?${encodeParams(params)}`

    if (isNil(snapshotId)) {
      return this.get(`/api/v1/projects/projects/${projectId}/exports/${key}/${query}`)
    } else {
      return this.get(`/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/exports/${key}/${query}`)
    }
  }

  static downloadProjectExport(projectId, key, snapshotId, display = false) {
    if (isNil(snapshotId)) {
      return this.download(`/api/v1/projects/projects/${projectId}/exports/${key}/download/`, display)
    } else {
      return this.download(
        `/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/exports/${key}/download/`, display
      )
    }
  }

  static submitProjectExport(projectId, key, snapshotId, formData) {
    if (isNil(snapshotId)) {
      return this.postFormData(`/api/v1/projects/projects/${projectId}/exports/${key}/`, formData)
    } else {
      return this.postFormData(
        `/api/v1/projects/projects/${projectId}/snapshots/${snapshotId}/exports/${key}/`, formData
      )
    }
  }

  static fetchImports(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/imports/`)
  }

  static uploadProjectImport(projectId, file) {
    const formData = new FormData()
    formData.append('uploaded_file', file)
    return this.postFormData(`/api/v1/projects/projects/${projectId}/imports/`, formData)
  }

  static fetchProjectImport(projectId, key, params = {}) {
    const query = isEmpty(params) ? '' : `?${encodeParams(params)}`

    return this.get(`/api/v1/projects/projects/${projectId}/imports/${key}/${query}`)
  }

  static submitProjectImport(projectId, key, formData) {
    return this.postFormData(`/api/v1/projects/projects/${projectId}/imports/${key}/`, formData)
  }

  static fetchProviders() {
    return this.get('/api/v1/projects/projects/providers/')
  }

  static fetchProjectIntegrations(projectId) {
    return this.get(`/api/v1/projects/projects/${projectId}/integrations/`)
  }

  static createProjectIntegration(projectId, data) {
    return this.post(`/api/v1/projects/projects/${projectId}/integrations/`, data)
  }

  static updateProjectIntegration(projectId, integrationId, data) {
    return this.put(`/api/v1/projects/projects/${projectId}/integrations/${integrationId}/`, data)
  }

  static deleteProjectIntegration(projectId, integrationId) {
    return this.delete(`/api/v1/projects/projects/${projectId}/integrations/${integrationId}/`)
  }

  static sendProjectIssueEmail(projectId, issueId, data) {
    return this.post(`/api/v1/projects/projects/${projectId}/issues/${issueId}/send-email/`, data)
  }

  static sendProjectIssueIntegration(projectId, issueId, data) {
    return this.post(`/api/v1/projects/projects/${projectId}/issues/${issueId}/send-integration/`, data)
  }

  static fetchOptions(projectId, optionsetId, searchText) {
    const params = { optionset: optionsetId, search: searchText || '' }
    return this.get(`/api/v1/projects/projects/${projectId}/options/?${encodeParams(params)}`)
  }

  static resolveConditions(projectId, payload) {
    return this.post(`/api/v1/projects/projects/${projectId}/resolve/`, payload)
  }
}
