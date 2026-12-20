import { createSlice } from '@reduxjs/toolkit'

import { actions as documentActions } from './documentSlice'
import { actions as integrationActions } from './integrationSlice'
import { actions as issueActions } from './issueSlice'
import { actions as memberActions } from './memberSlice'
import { actions as progressActions } from './progressSlice'
import { actions as projectActions } from './projectSlice'
import { actions as snapshotActions } from './snapshotSlice'

const initialState = []

const clearErrors = () => []

const appendError = (state, action) => {
  state.push({ actionType: action.type, ...action.payload })
}

const projectErrorsSlice = createSlice({
  name: 'projectErrors',
  initialState,
  reducers: {
    clearProjectErrors: clearErrors
  },
  extraReducers: builder => {
    builder.addCase(documentActions.fetchProjectViewsInit, clearErrors)
    builder.addCase(documentActions.fetchProjectViewsError, appendError)
    builder.addCase(documentActions.fetchSendIssueAnswersInit, clearErrors)
    builder.addCase(documentActions.fetchSendIssueAnswersError, appendError)
    builder.addCase(documentActions.fetchAnswersInit, clearErrors)
    builder.addCase(documentActions.fetchAnswersError, appendError)
    builder.addCase(documentActions.fetchViewInit, clearErrors)
    builder.addCase(documentActions.fetchViewError, appendError)
    builder.addCase(documentActions.fetchProjectFilesInit, clearErrors)
    builder.addCase(documentActions.fetchProjectFilesError, appendError)

    builder.addCase(integrationActions.fetchProjectIntegrationsInit, clearErrors)
    builder.addCase(integrationActions.fetchProjectIntegrationsError, appendError)
    builder.addCase(integrationActions.createProjectIntegrationInit, clearErrors)
    builder.addCase(integrationActions.createProjectIntegrationError, appendError)
    builder.addCase(integrationActions.updateProjectIntegrationInit, clearErrors)
    builder.addCase(integrationActions.updateProjectIntegrationError, appendError)
    builder.addCase(integrationActions.deleteProjectIntegrationInit, clearErrors)
    builder.addCase(integrationActions.deleteProjectIntegrationError, appendError)

    builder.addCase(issueActions.fetchProjectIssuesInit, clearErrors)
    builder.addCase(issueActions.fetchProjectIssuesError, appendError)
    builder.addCase(issueActions.sendProjectIssueEmailInit, clearErrors)
    builder.addCase(issueActions.sendProjectIssueEmailError, appendError)
    builder.addCase(issueActions.sendProjectIssueIntegrationInit, clearErrors)
    builder.addCase(issueActions.sendProjectIssueIntegrationError, appendError)

    builder.addCase(memberActions.fetchProjectMembersInit, clearErrors)
    builder.addCase(memberActions.fetchProjectMembersError, appendError)
    builder.addCase(memberActions.fetchProjectInvitesInit, clearErrors)
    builder.addCase(memberActions.fetchProjectInvitesError, appendError)
    builder.addCase(memberActions.createProjectMemberInit, clearErrors)
    builder.addCase(memberActions.createProjectMemberError, appendError)
    builder.addCase(memberActions.updateProjectMemberInit, clearErrors)
    builder.addCase(memberActions.updateProjectMemberError, appendError)
    builder.addCase(memberActions.deleteProjectMemberInit, clearErrors)
    builder.addCase(memberActions.deleteProjectMemberError, appendError)
    builder.addCase(memberActions.sendInviteInit, clearErrors)
    builder.addCase(memberActions.sendInviteError, appendError)
    builder.addCase(memberActions.updateProjectInviteInit, clearErrors)
    builder.addCase(memberActions.updateProjectInviteError, appendError)
    builder.addCase(memberActions.deleteProjectInviteInit, clearErrors)
    builder.addCase(memberActions.deleteProjectInviteError, appendError)
    builder.addCase(memberActions.leaveProjectInit, clearErrors)
    builder.addCase(memberActions.leaveProjectError, appendError)

    builder.addCase(progressActions.fetchNavigationInit, clearErrors)
    builder.addCase(progressActions.fetchNavigationError, appendError)
    builder.addCase(progressActions.fetchProgressInit, clearErrors)
    builder.addCase(progressActions.fetchProgressError, appendError)
    builder.addCase(progressActions.updateProgressInit, clearErrors)
    builder.addCase(progressActions.updateProgressError, appendError)

    builder.addCase(projectActions.fetchProjectInit, clearErrors)
    builder.addCase(projectActions.fetchProjectError, appendError)
    builder.addCase(projectActions.fetchProjectHierarchyInit, clearErrors)
    builder.addCase(projectActions.fetchProjectHierarchyError, appendError)
    builder.addCase(projectActions.fetchCatalogsInit, clearErrors)
    builder.addCase(projectActions.fetchCatalogsError, appendError)
    builder.addCase(projectActions.updateProjectInit, clearErrors)
    builder.addCase(projectActions.updateProjectError, appendError)
    builder.addCase(projectActions.deleteProjectInit, clearErrors)
    builder.addCase(projectActions.deleteProjectError, appendError)
    builder.addCase(projectActions.fetchProjectVisibilityInit, clearErrors)
    builder.addCase(projectActions.fetchProjectVisibilityError, appendError)

    builder.addCase(snapshotActions.fetchProjectSnapshotsInit, clearErrors)
    builder.addCase(snapshotActions.fetchProjectSnapshotsError, appendError)
    builder.addCase(snapshotActions.createSnapshotInit, clearErrors)
    builder.addCase(snapshotActions.createSnapshotError, appendError)
    builder.addCase(snapshotActions.updateSnapshotInit, clearErrors)
    builder.addCase(snapshotActions.updateSnapshotError, appendError)
    builder.addCase(snapshotActions.deleteSnapshotInit, clearErrors)
    builder.addCase(snapshotActions.deleteSnapshotError, appendError)
  }
})

export const actions = projectErrorsSlice.actions

export default projectErrorsSlice.reducer
