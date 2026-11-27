// Caches a successful dynamic import, but never caches a failure: a transient network error or a
// redeploy that replaced hashed chunk files must be retryable without reloading the whole application.
export function retryable(loader) {
  let pending;
  return () => {
    pending ??= loader().catch(error => { pending = undefined; throw error; });
    return pending;
  };
}
