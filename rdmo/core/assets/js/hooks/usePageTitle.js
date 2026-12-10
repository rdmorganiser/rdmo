import { useEffect } from 'react'
import { isNil } from 'lodash'

import { siteName } from '../utils/meta'

const usePageTitle = (...parts) => {
  const titleParts = parts.filter((part) => !isNil(part) && part !== '')
  if (titleParts.length && siteName) titleParts.push(siteName)

  const pageTitle = titleParts.join(' · ')

  useEffect(() => {
    if (pageTitle) document.title = pageTitle
  }, [pageTitle])
}

export default usePageTitle
