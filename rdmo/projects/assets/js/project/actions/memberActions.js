import { addToPending, removeFromPending } from 'rdmo/core/assets/js/actions/pendingActions'
import { serializeError } from 'rdmo/core/assets/js/utils/errors'
import { baseUrl } from 'rdmo/core/assets/js/utils/meta'

import { actions } from '../reducers/memberSlice'
import { actions as projectActions } from '../reducers/projectSlice'
import { projectId } from '../utils/meta'

import ProjectApi from '../api/ProjectApi'

export function fetchProjectMembers() {
  return function (dispatch) {
    dispatch(addToPending('fetchProjectMembers'))
    dispatch(actions.fetchProjectMembersInit())

    return Promise.all([
      ProjectApi.fetchProjectMembers(projectId),
      ProjectApi.fetchProjectMemberHierarchy(projectId)
    ])
      .then(([members, memberHierarchy]) => {
        const allMembers = [...members, ...memberHierarchy]
        dispatch(actions.fetchProjectMembersSuccess(allMembers))
        return allMembers
      })
      .catch(error => {
        dispatch(actions.fetchProjectMembersError(serializeError(error)))
      })
      .finally(() => dispatch(removeFromPending('fetchProjectMembers')))
  }
}

export function fetchProjectInvites() {
  return function (dispatch) {
    dispatch(addToPending('fetchProjectInvites'))
    dispatch(actions.fetchProjectInvitesInit())

    return ProjectApi.fetchProjectInvites(projectId)
      .then(invites => {
        dispatch(removeFromPending('fetchProjectInvites'))
        dispatch(actions.fetchProjectInvitesSuccess(invites))
      })
      .catch(error => {
        dispatch(removeFromPending('fetchProjectInvites'))
        dispatch(actions.fetchProjectInvitesError(serializeError(error)))
      })
  }
}

export function createProjectMember(data) {
  return function (dispatch) {
    dispatch(addToPending('createProjectMember'))
    dispatch(actions.createProjectMemberInit())

    return ProjectApi.createMember(projectId, data)
      .then(member => {
        dispatch(removeFromPending('createProjectMember'))
        dispatch(actions.createProjectMemberSuccess(member))
      })
      .catch(error => {
        dispatch(removeFromPending('createProjectMember'))
        dispatch(actions.createProjectMemberError(serializeError(error)))
        throw error
      })
  }
}

export function updateProjectMember(memberId, data) {
  return function (dispatch) {
    dispatch(addToPending('updateProjectMember'))
    dispatch(actions.updateProjectMemberInit())

    return ProjectApi.updateMember(projectId, memberId, data)
      .then(member => {
        dispatch(actions.updateProjectMemberSuccess({ ...member, id: memberId }))

        // member updates can lead to a permission change for owner <-> last owner cases
        // project with permissions needs to be fetched
        return ProjectApi.fetchProject(projectId)
          .then(project => {
            dispatch(projectActions.updateProjectSuccess({ project }))
          })
          .catch(error => {
            dispatch(projectActions.fetchProjectError(serializeError(error)))
          })
      })
      .catch(error => {
        dispatch(actions.updateProjectMemberError(serializeError(error)))
        throw error
      })
      .finally(() => dispatch(removeFromPending('updateProjectMember')))
  }
}

export function deleteProjectMember(memberId) {
  return function (dispatch) {
    dispatch(addToPending('deleteProjectMember'))
    dispatch(actions.deleteProjectMemberInit())

    return ProjectApi.deleteMember(projectId, memberId)
      .then(() => {
        dispatch(removeFromPending('deleteProjectMember'))
        dispatch(actions.deleteProjectMemberSuccess(memberId))
      })
      .catch(error => {
        dispatch(removeFromPending('deleteProjectMember'))
        dispatch(actions.deleteProjectMemberError(serializeError(error)))
        throw error
      })
  }
}

export function sendProjectInvite(data) {
  return function (dispatch) {
    dispatch(addToPending('sendInvite'))
    dispatch(actions.sendInviteInit())

    return ProjectApi.sendInvite(projectId, data)
      .then(invite => {
        dispatch(removeFromPending('sendInvite'))
        dispatch(actions.sendInviteSuccess(invite))
      })
      .catch(error => {
        dispatch(removeFromPending('sendInvite'))
        dispatch(actions.sendInviteError(serializeError(error)))
        throw error
      })
  }
}

export function updateProjectInvite(inviteId, data) {
  return function (dispatch) {
    dispatch(addToPending('updateProjectInvite'))
    dispatch(actions.updateProjectInviteInit())

    return ProjectApi.updateInvite(projectId, inviteId, data)
      .then(invite => {
        dispatch(removeFromPending('updateProjectInvite'))
        dispatch(actions.updateProjectInviteSuccess({ ...invite, id: inviteId }))
      })
      .catch(error => {
        dispatch(removeFromPending('updateProjectInvite'))
        dispatch(actions.updateProjectInviteError(serializeError(error)))
        throw error
      })
  }
}

export function deleteProjectInvite(inviteId) {
  return function (dispatch) {
    dispatch(addToPending('deleteProjectInvite'))
    dispatch(actions.deleteProjectInviteInit())

    return ProjectApi.deleteInvite(projectId, inviteId)
      .then(() => {
        dispatch(removeFromPending('deleteProjectInvite'))
        dispatch(actions.deleteProjectInviteSuccess(inviteId))
      })
      .catch(error => {
        dispatch(removeFromPending('deleteProjectInvite'))
        dispatch(actions.deleteProjectInviteError(serializeError(error)))
        throw error
      })
  }
}

export function leaveProject(memberId, { redirect = false } = {}) {
  return function (dispatch) {
    dispatch(addToPending('leaveProject'))
    dispatch(actions.leaveProjectInit())

    return ProjectApi.leaveProject(projectId)
      .then(() => {
        dispatch(removeFromPending('leaveProject'))
        dispatch(actions.leaveProjectSuccess(memberId))
        if (redirect) {
          window.location.href = `${baseUrl}/projects/`
          return
        }
      })
      .catch(error => {
        dispatch(removeFromPending('leaveProject'))
        dispatch(actions.leaveProjectError(serializeError(error)))
        throw error
      })
  }
}
