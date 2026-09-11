(function(){
  const STORAGE_KEY='lo-mehakim-config-v2';
  const secure=!!(window.crypto && window.crypto.subtle && window.indexedDB && window.isSecureContext);
  window.__LOMEHAKIM_SECURE_STORAGE=secure;
  if(secure)return;

  const original=Storage.prototype.setItem;
  Storage.prototype.setItem=function(key,value){
    if(String(key)===STORAGE_KEY){
      console.warn('Secure persistent storage unavailable; sensitive support-circle data was not persisted.');
      return;
    }
    return original.call(this,key,value);
  };
})();
