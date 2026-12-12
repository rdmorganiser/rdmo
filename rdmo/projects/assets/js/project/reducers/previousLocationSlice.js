import { createSlice } from '@reduxjs/toolkit'

const initialState = null

const previousLocationSlice = createSlice({
  name: 'previousLocation',
  initialState,
  reducers: {
    setPreviousLocation(state, action) {
      return action.payload
    }
  }
})

export const actions = previousLocationSlice.actions

export default previousLocationSlice.reducer
