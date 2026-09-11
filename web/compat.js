(function(){
  const isAppleMobile = /iPhone|iPad|iPod/i.test(navigator.userAgent);
  const originalCall = window.call;
  const originalSms = window.sms;

  async function copyText(value){
    try{
      if(navigator.clipboard && window.isSecureContext){
        await navigator.clipboard.writeText(value);
        return true;
      }
    }catch(e){}
    return false;
  }

  window.call = async function(phone){
    const value = String(phone || '');
    if(isAppleMobile && /[*#]/.test(value)){
      const copied = await copyText(value);
      if(copied){
        alert(`המספר ${value} הועתק. בגלל מגבלה של iPhone במספרי כוכבית, פתח/י את החייגן והדבק/י אותו.`);
      }else{
        alert(`ב־iPhone יש לחייג ידנית ${value}.`);
      }
      return;
    }
    return originalCall(value);
  };

  window.sms = async function(phone, message){
    const value = String(phone || '');
    if(isAppleMobile){
      const copied = await copyText(String(message || ''));
      if(copied){
        alert('ההודעה הועתקה. אפליקציית ההודעות תיפתח לנמען; הדבק/י ושלח/י.');
      }
      location.href = `sms:${encodeURIComponent(value)}`;
      return;
    }
    return originalSms(value, message);
  };
})();
