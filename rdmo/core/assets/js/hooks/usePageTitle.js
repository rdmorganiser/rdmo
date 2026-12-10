import { useEffect } from 'react'

import { siteName } from '../utils/meta'

const usePageTitle = (pageTitle, sectionLabel) => {
  useEffect(() => {
    if (typeof pageTitle === 'string' && pageTitle) {
      document.title = [sectionLabel, pageTitle, siteName]
        .filter((part) => typeof part === 'string' && part)
        .join(' · ')
    }
  }, [pageTitle, sectionLabel])
}

export default usePageTitle
