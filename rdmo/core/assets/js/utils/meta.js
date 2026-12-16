// take information from the <head> of the django template

export const baseUrl = document.querySelector('meta[name="baseurl"]').content.replace(/\/+$/, '')

export const staticUrl = document.querySelector('meta[name="staticurl"]').content.replace(/\/+$/, '')

export const siteId = Number(document.querySelector('meta[name="site_id"]').content)

export const siteName = document.querySelector('meta[name="site_name"]').content

export const language = document.querySelector('meta[name="language"]').content

export const csrfHeaderName = document.querySelector('meta[name="csrf-header-name"]').content

export const csrfToken = document.querySelector('meta[name="csrf-token"]').content

export const storeId = document.querySelector('meta[name="store-id"]')?.content

export const isAuthenticated = document.querySelector('meta[name="authenticated"]')?.content === 'true'
