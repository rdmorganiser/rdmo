import { useEffect } from 'react'
import { isNil } from 'lodash'

import { siteName } from '../utils/meta'

const usePageTitle = (pageTitle, sectionLabel) => {
  useEffect(() => {
    if (typeof pageTitle === 'string' && pageTitle) {
      document.title = [sectionLabel, pageTitle, siteName]
        .filter((part) => !isNil(part) && part !== '')
        .join(' · ')
    }
  }, [pageTitle, sectionLabel])
}

export default usePageTitle
