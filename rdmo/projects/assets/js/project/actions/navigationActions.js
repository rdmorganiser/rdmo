import { isNil } from 'lodash'

import * as groupsActions from 'rdmo/core/assets/js/actions/groupsActions'
import * as sitesActions from 'rdmo/core/assets/js/actions/sitesActions'
import { selectConfig } from 'rdmo/core/assets/js/reducers/configSlice'
import { decodeParams } from 'rdmo/core/assets/js/utils/api'

import * as projectFieldsActions from '../../common/actions/projectFieldsActions'
import * as rolesActions from '../../common/actions/rolesActions'
import { selectPermissions } from '../../common/selectors/permissions'

import { clearCurrentView, fetchAnswers, fetchProjectViews, fetchQuestions, fetchView } from './documentActions'
import { fetchExport, fetchExports } from './exportActions'
import { clearUploadError, fetchImport, fetchImports } from './importActions'
import { fetchProjectIssues } from './issueActions'
import { setLocation, setPreviousLocation } from './locationActions'
import { fetchProjectInvites, fetchProjectMemberships } from './membershipActions'
import { fetchNavigation, fetchProgress } from './progressActions'
import { fetchCatalogs, fetchProject, fetchProjectHierarchy } from './projectActions'
import { fetchContinue, fetchPage, storeDefaultValues } from './questionnaireActions'
import { fetchProjectSnapshots } from './snapshotActions'

export function navigateDashboard(location, back = null) {
  return (dispatch, getState) => {
    // the store still holds the location we are navigating away from
    const currentLocation = getState().location

    // store unsaved defaults when leaving a questionnaire page
    const storeDefaults = () => (
      (currentLocation.area == 'questionnaire' && !isNil(currentLocation.pageId)) ? (
        dispatch(storeDefaultValues())
      ) : (
        Promise.resolve()
      )
    )

    // re-fetch the project before showing the information, since the values of the project fields
    // might have changed in the questionnaire (the form copies the project into its state when it is shown)
    const refetchProject = () => (
      (location.area == 'information') ? (
        dispatch(fetchProject()).catch(() => {})
      ) : (
        Promise.resolve()
      )
    )

    return storeDefaults().then(refetchProject).then(() => {
      // for the questionnaire, the location and store are updated after the page is fetched,
      // since pages might be skipped
      if (location.area == 'questionnaire') {
        if (isNil(location.pageId)) {
          dispatch(fetchContinue())
          dispatch(fetchNavigation())
          dispatch(fetchProgress())
          dispatch(setLocation(location))
          return
        } else {
          return dispatch(fetchPage(location.pageId, back)).then((page) => {
            if (page) {
              dispatch(setLocation({...location, pageId: page.id}))
            } else if (getState().questionnaire.done) {
              dispatch(navigateDashboard({area: 'questionnaire'}))
            } else {
              dispatch(setLocation(location))
            }
          })
        }
      }

      // for all other areas, the location and store are updated first
      dispatch(setLocation(location))

      const state = getState()
      const permissions = selectPermissions(state)

      // the query string is passed on to export and import plugins
      const params = decodeParams(window.location.search)

      switch (location.area) {
        case 'dashboard':
          dispatch(fetchProjectIssues()).catch(() => {})
          break
        case 'information':
          dispatch(fetchProjectHierarchy())
          dispatch(fetchCatalogs())
          dispatch(projectFieldsActions.fetchProjectFields())
          if (permissions.can_view_visibility) {
            if (state.settings.multisite && permissions.can_view_site) {
              dispatch(sitesActions.fetchSites()).catch(() => {})
            }
            if (state.settings.groups && permissions.can_view_group) {
              dispatch(groupsActions.fetchGroups()).catch(() => {})
            }
          }
          break
        case 'memberships':
          dispatch(rolesActions.fetchRoles())
          dispatch(fetchProjectMemberships())
          if (permissions.can_view_invite) {
            dispatch(fetchProjectInvites())
          }
          break
        case 'documents':
          dispatch(fetchProjectSnapshots())
          dispatch(fetchProjectViews())
          break
        case 'snapshots':
          dispatch(fetchProjectSnapshots())
          if (isNil(location.snapshotId)) {
            // /snapshots/
            if (permissions.can_export_snapshot) {
              dispatch(fetchExports())
            }
          } else if (!isNil(location.exportKey)) {
            // /snapshots/1/exports/xml/
            dispatch(fetchExports())
            dispatch(setPreviousLocation(currentLocation))
            dispatch(fetchExport(location.exportKey, location.snapshotId, params)).then((response) => {
              if (response?.location) {
                dispatch(navigateDashboard(response.location))
              }
            })
          } else {
            // /snapshots/1/
            dispatch(fetchProjectViews())
          }
          break
        case 'transfer':
          dispatch(clearUploadError())
          dispatch(fetchExports())
          dispatch(fetchImports())

          if (isNil(location.exportKey) && isNil(location.importKey)) {
            dispatch(setPreviousLocation(null))
          } else {
            dispatch(setPreviousLocation(currentLocation))
          }

          if (!isNil(location.exportKey)) {
            dispatch(fetchExport(location.exportKey, null, params)).then((response) => {
              if (response?.location) {
                dispatch(navigateDashboard(response.location))
              }
            })
          } else if (!isNil(location.importKey)) {
            dispatch(fetchImport(location.importKey, params)).then((response) => {
              if (response?.location) {
                dispatch(navigateDashboard(response.location))
              }
            })
          }
          break
      }

      if (!isNil(location.viewId)) {
        // /documents/views/
        dispatch(fetchView(location.snapshotId, location.viewId))
      } else if ('questions' == location.detail) {
        // /documents/questions/
        dispatch(fetchQuestions({
          include_help: selectConfig(getState(), 'document.includeHelp', false)
        }))
      } else if ( 'answers' == location.detail) {
        // /documents/answers/
        dispatch(fetchAnswers(location.snapshotId, {
          include_help: selectConfig(getState(), 'document.includeHelp', false)
        }))
      } else {
        dispatch(clearCurrentView())
      }
    })
  }
}
