import { isNil } from 'lodash'

import { baseUrl } from 'rdmo/core/assets/js/utils/meta'

import { projectId } from '../utils/meta'

export const locationKeys = ['area', 'snapshotId', 'viewId', 'pageId', 'detail', 'exportKey', 'importKey']

export const parseLocation = () => {
  let pathname = window.location.pathname
  let location = {
    'area': 'dashboard'
  }

  if (pathname.length > 1) {
    pathname = pathname.replace(/\/+$/, '')
  }

  const patterns = [
    /\/projects\/\d+\/(?<area>(snapshots))\/(?<snapshotId>\d+)\/views\/(?<viewId>\d+)[/]*$/,
    /\/projects\/\d+\/(?<area>(snapshots))\/(?<snapshotId>\d+)\/exports\/(?<exportKey>[\w-]+)[/]*$/,
    /\/projects\/\d+\/(?<area>(snapshots))\/(?<snapshotId>\d+)\/(?<detail>[a-z-]+)[/]*$/,
    /\/projects\/\d+\/(?<area>(snapshots))\/(?<snapshotId>\d+)[/]*$/,
    /\/projects\/\d+\/(?<area>(interview))\/(?<pageId>\d+)[/]*$/,
    /\/projects\/\d+\/(?<area>(transfer))\/exports\/(?<exportKey>[\w-]+)[/]*$/,
    /\/projects\/\d+\/(?<area>(transfer))\/imports\/(?<importKey>[\w-]+)[/]*$/,
    /\/projects\/\d+\/(?<area>[a-z-]+)\/views\/(?<viewId>\d+)[/]*$/,
    /\/projects\/\d+\/(?<area>[a-z-]+)\/(?<detail>[a-z-]+)[/]*$/,
    /\/projects\/\d+\/(?<area>[a-z-]+)[/]*$/
  ]

  for (const pattern of patterns) {
    const match = pathname.match(pattern)
    if (match) {
      location = match.groups
      break
    }
  }

  if (location.importKey === 'parent' && new URLSearchParams(window.location.search).get('preview') === '1') {
    location.previewParent = true
  }

  return location
}

export const updateLocation = (location) => {
  const pathname = buildPath(location)
  if (pathname != window.location.pathname) {
    history.pushState(null, null, pathname)
  }
}

export const buildPath = ({ area, snapshotId, viewId, pageId, detail, exportKey, importKey }) => {
  const segments = [baseUrl, 'projects', projectId]

  if (!isNil(area) && area != 'dashboard') {
    segments.push(area)
  }
  if (!isNil(snapshotId)) segments.push(snapshotId)
  if (!isNil(pageId)) segments.push(pageId)
  if (!isNil(viewId)) segments.push('views', viewId)
  if (!isNil(detail)) segments.push(detail)
  if (!isNil(exportKey)) segments.push('exports', exportKey)
  if (!isNil(importKey)) segments.push('imports', importKey)

  return segments.join('/') + '/'
}
