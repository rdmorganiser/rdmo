import { isNil } from 'lodash'

import { actions } from '../reducers/locationSlice'
import { actions as previousLocationActions } from '../reducers/previousLocationSlice'
import { updateLocation } from '../utils/location'

export function setLocation(location) {
  return (dispatch) => {
    // update the location in the url
    updateLocation(location)

    // update the location in the store
    dispatch(actions.setLocation(location))
  }
}

export function setPreviousLocation(location) {
  return previousLocationActions.setPreviousLocation(isNil(location?.area) ? null : location)
}
