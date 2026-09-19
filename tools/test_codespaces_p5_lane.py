from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]

def require(cond,msg):
    if not cond:
        raise SystemExit(msg)

def main():
    dispatcher=ROOT/'ci/codespaces_resume_current_gate.sh'
    runner=ROOT/'ci/codespaces_p5_from_p4.sh'
    publisher=ROOT/'ci/publish_codespaces_p5_evidence.sh'
    config=ROOT/'.devcontainer/p5/devcontainer.json'

    for p in (dispatcher,runner,publisher,config):
        require(p.is_file(), f'missing {p.relative_to(ROOT)}')

    d=dispatcher.read_text()
    require('P4_PASS_P5_OPEN' in d, 'dispatcher missing current state')
    require('codespaces_p5_from_p4.sh' in d, 'dispatcher missing P5 route')

    r=runner.read_text()
    require('sdkmanager \"platform-tools\" \"emulator\"' in r, 'runner must bootstrap Android runtime tools without rebuilding product')
    require('sdkmanager --licenses' not in r, 'runner may not auto-accept Android SDK legal terms')
    require('licenses/android-sdk-license' in r, 'runner must require pre-accepted Android SDK license state')
    for needle in ('SOS_CURRENT_TEST.apk','P4_INDEPENDENT_RECEIPT.json','p5_emulator_from_p4.sh','/dev/kvm','-accel off','android-28','P5_EXECUTOR_MODE.txt','P5_RECEIPT.json','P5_EXECUTOR_SMS_HANDLER.txt','android.intent.action.SENDTO','EXECUTOR_CAPABILITY_NO_SMS_HANDLER'):
        require(needle in r, f'runner missing {needle}')
    for forbidden in ('android_candidate_build.sh','gradle ',':assemble','bundleRelease','--resign'):
        require(forbidden not in r, f'runner may not rebuild/re-sign product: {forbidden}')

    p=publisher.read_text()
    for needle in ('p5_receipt_contract_check.sh','evidence/sos-p5-codespaces-$SOURCE_SHA','P5_RECEIPT.json','git push origin','REMOTE_REQUIRED_FILES','EVIDENCE_SHA256SUMS.txt','EVIDENCE_MANIFEST.txt','P5_DEVICE.txt','INSTALLED_APK_SHA256.txt','fallback-logcat.txt','fallback-activity.txt','P5_EXECUTOR_MODE.txt','P5_EXECUTOR_SMS_HANDLER.txt','package.txt','logcat.txt','EVIDENCE_BUNDLE_VERIFIED'):
        require(needle in p, f'publisher missing {needle}')
    require('git push --force' not in p and 'git push -f' not in p, 'publisher must never force push')

    cfg=json.loads(config.read_text())
    require('runArgs' not in cfg or '--device=/dev/kvm' not in cfg.get('runArgs',[]), 'default P5 Codespaces config must not hard-require host KVM')
    require('codespaces_resume_current_gate.sh' in cfg['postCreateCommand'], 'P5 config missing dispatcher postCreate')
    require('codespaces_resume_current_gate.sh' in cfg['postStartCommand'], 'P5 config missing dispatcher postStart')

    print('CODESPACES_P5_LANE_STATIC_PASS')

if __name__=='__main__':
    main()
