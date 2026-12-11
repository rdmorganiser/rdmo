import { useEffect } from 'react'
import { isNil } from 'lodash'

import { siteName } from '../utils/meta'

const useHtmlTitle = (...parts) => {
  const titleParts = parts.filter((part) => !isNil(part) && part !== '')
  if (titleParts.length && siteName) titleParts.push(siteName)

  const htmlTitle = titleParts.join(' · ')

  useEffect(() => {
    if (htmlTitle) document.title = htmlTitle
  }, [htmlTitle])
}

export default useHtmlTitle
