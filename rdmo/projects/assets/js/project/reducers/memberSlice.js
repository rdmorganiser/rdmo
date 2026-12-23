import { createSlice } from '@reduxjs/toolkit'

const initialState = {
  members: null,
  invites: null
}

const removeMember = (state, action) => {
  state.members = state.members?.filter(m => m.id !== action.payload)
}

const keepState = state => state

const memberSlice = createSlice({
  name: 'member',
  initialState,
  reducers: {
    fetchProjectMembersInit: keepState,
    fetchProjectMembersSuccess(state, action) {
      state.members = action.payload
    },
    fetchProjectMembersError: keepState,
    fetchProjectInvitesInit: keepState,
    fetchProjectInvitesSuccess(state, action) {
      state.invites = action.payload
    },
    fetchProjectInvitesError: keepState,
    createProjectMemberInit: keepState,
    createProjectMemberSuccess(state, action) {
      state.members = [...(state.members || []), action.payload]
    },
    createProjectMemberError: keepState,
    updateProjectMemberInit: keepState,
    updateProjectMemberSuccess(state, action) {
      state.members = state.members?.map(m => (
        m.id == action.payload.id ? { ...m, role: action.payload.role } : m
      ))
    },
    updateProjectMemberError: keepState,
    deleteProjectMemberInit: keepState,
    deleteProjectMemberSuccess: removeMember,
    deleteProjectMemberError: keepState,
    sendInviteInit: keepState,
    sendInviteSuccess(state, action) {
      state.invites = [...(state.invites || []), action.payload]
    },
    sendInviteError: keepState,
    updateProjectInviteInit: keepState,
    updateProjectInviteSuccess(state, action) {
      state.invites = state.invites?.map(i => (
        i.id == action.payload.id ? { ...i, role: action.payload.role } : i
      ))
    },
    updateProjectInviteError: keepState,
    deleteProjectInviteInit: keepState,
    deleteProjectInviteSuccess(state, action) {
      state.invites = state.invites.filter(i => i.id !== action.payload)
    },
    deleteProjectInviteError: keepState,
    leaveProjectInit: keepState,
    leaveProjectSuccess: removeMember,
    leaveProjectError: keepState
  }
})

export const actions = memberSlice.actions

export default memberSlice.reducer
