#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
WF=ROOT/'.github/workflows/release-product.yml'
MATERIALIZER=ROOT/'ci/materialize_canonical_p4_apk.sh'
POLICY=ROOT/'tools/check_play_policy_package.py'
SIGNED=ROOT/'tools/check_signed_release_evidence.py'
EQUIV=ROOT/'tools/check_release_apk_semantic_equivalence.py'
PUBLIC_GATE=ROOT/'tools/check_public_release_readiness.py'
READINESS=ROOT/'docs/SOS_PUBLIC_RELEASE_READINESS.json'

FROZEN_SOURCE='af6f71cc14e8721022f0e1aa442d11b9b4d52223'
FROZEN_REF='build/sos-rc-2026-09-18-af6f71cc14e8721022f0e1aa442d11b9b4d52223'
APK='c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734'

def fail(msg): raise SystemExit('RELEASE_WORKFLOW_CONTRACT_FAIL: '+msg)
def read(path):
    if not path.is_file(): fail('missing '+str(path.relative_to(ROOT)))
    return path.read_text(encoding='utf-8')
def req(text,needle,label):
    if needle not in text: fail(label+': missing '+needle)

def step_block(text,name):
    marker='- name: '+name
    if marker not in text:
        fail('workflow step missing: '+name)
    tail=text.split(marker,1)[1]
    return tail.split('\n      - name:',1)[0]

def main():
    w=read(WF); m=read(MATERIALIZER); p=read(POLICY); s=read(SIGNED); e=read(EQUIV); g=read(PUBLIC_GATE); r=read(READINESS)
    req(w,'path: controller','controller checkout')
    req(w,'path: product','product checkout')
    req(w,'ref: ${{ github.sha }}','immutable controller checkout')
    if 'persist-credentials: true' in w:
        fail('release workflow must not persist GitHub checkout credentials')
    controller_checkout=step_block(w,'Checkout immutable release controller')
    product_checkout=step_block(w,'Checkout exact frozen product RC')
    req(controller_checkout,'persist-credentials: false','controller credential isolation')
    req(product_checkout,'persist-credentials: false','frozen product credential isolation')
    req(w,'SOS_FROZEN_SOURCE_SHA: '+FROZEN_SOURCE,'frozen source')
    req(w,'SOS_FROZEN_SOURCE_REF: '+FROZEN_REF,'frozen ref')
    req(w,'SOS_CANONICAL_APK_SHA256: '+APK,'canonical APK')
    req(w,'working-directory: product','product build directory')
    req(w,'bash ../controller/ci/assert_release_source.sh','frozen product assertion')
    req(w,'bash ci/android_signed_release.sh','product-owned release builder')
    for needle in ('controller/docs/PRIVACY_HE.md','controller/web/privacy.html','controller/org-config/store-listing-he.json','controller/docs/GOOGLE_PLAY_DATA_SAFETY_HE.md','controller/docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md','controller/docs/GOOGLE_PLAY_HEALTH_DECLARATION_HE.md','check_play_policy_package.py','PLAY_POLICY_PACKAGE_RECEIPT.json'):
        req(w,needle,'policy evidence binding')
    req(w,'materialize_canonical_p4_apk.sh','canonical P4 materialization')
    req(w,'check_release_apk_semantic_equivalence.py','semantic equivalence')
    req(w,'check_signed_release_evidence.py','final signed evidence gate')
    req(w,'CONTROLLER_COMMIT.txt','release controller provenance evidence')
    req(w,'"$GITHUB_SHA"','controller SHA evidence source')
    req(w,'product/dist/release/','only verified product evidence uploaded')
    req(w,'actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02','pinned upload action')
    cleanup=step_block(w,'Remove protected signing material')
    req(cleanup,'if: always()','signing cleanup must always run')
    req(cleanup,'$RUNNER_TEMP/lo-mehakim-release.jks','signing cleanup keystore target')
    req(cleanup,'shred -u','signing cleanup secure-delete attempt')
    req(cleanup,'rm -f','signing cleanup fallback')
    req(cleanup,'test ! -e "$KEYSTORE"','signing cleanup verification')
    for needle in ('p4ArtifactBranch','p4ArtifactCommit','p4IndependentEvidenceBranch','p4IndependentEvidenceCommit','P4_INDEPENDENT_RECEIPT.json','promotionEligible','independentRetrievalVerified','sha256sum'):
        req(m,needle,'canonical P4 materializer')
    req(m,FROZEN_SOURCE,'materializer frozen source')
    req(m,APK,'materializer canonical APK')
    for needle in ('SOS_PLAY_POLICY_PACKAGE_STATIC_RECEIPT','smsDeclarationSha256','dataSafetySha256','healthDeclarationSha256','privacySha256','publicPrivacySha256','storeListingSha256'):
        req(p,needle,'Play policy receipt')
    for needle in ('PLAY_POLICY_PACKAGE_RECEIPT.json','RELEASE_APK_EQUIVALENCE.json','CONTROLLER_COMMIT.txt','releaseControllerSha','playPolicyPackageSha256','semanticEquivalenceSha256','GOOGLE_PLAY_HEALTH_DECLARATION_HE.md','healthDeclarationSha256','RELEASE_PRIVACY_HE.md','RELEASE_PUBLIC_PRIVACY.html','RELEASE_STORE_LISTING_HE.json'):
        req(s,needle,'signed evidence verifier')
    req(e,APK,'equivalence canonical baseline')
    req(e,'IGNORED_PREFIXES=("META-INF/",)','signature-only ignore boundary')
    req(e,'IGNORED_EXACT={"AndroidManifest.xml"}','manifest-only ignore boundary')
    req(e,'allComparedEntryHashesEqual','entry hash equality')
    for needle in (
        'durableAcceptanceEvidence',
        'READY_FOR_PUBLIC_RELEASE',
        'git("ls-remote","--exit-code","origin"',
        'git("fetch","--no-tags","--depth=1","origin",commit)',
        'evidence/sos-p5-pass-',
        'evidence/sos-p6-carrier-',
        'evidence/sos-api36-final-',
        'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT',
        'SOS_P6_PHYSICAL_CARRIER_ACCEPTANCE_RECEIPT',
        'SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT',
        'durable receipt SHA256 mismatch',
        'durable receipt frozen identity mismatch',
    ):
        req(g,needle,'public release durable acceptance gate')
    for needle in (
        '"durableAcceptanceEvidence"',
        '"p5"',
        '"p6"',
        '"api36"',
        '"receiptSha256"',
        'remote durable P5/P6/API36 receipt verification before public-release PASS',
    ):
        req(r,needle,'public release readiness durable evidence ledger')
    print('RELEASE_WORKFLOW_CONTRACT_PASS')

if __name__=='__main__': main()
