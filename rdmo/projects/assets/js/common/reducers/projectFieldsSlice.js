import { createSlice } from '@reduxjs/toolkit'

const initialState = {
  projectFields: [],
}

const projectFieldsSlice = createSlice({
  name: 'projectFields',
  initialState,
  reducers: {
    fetchProjectFieldsSuccess(state, action) {
      state.projectFields = action.payload
    }
  }
})

export const actions = projectFieldsSlice.actions

export default projectFieldsSlice.reducer
