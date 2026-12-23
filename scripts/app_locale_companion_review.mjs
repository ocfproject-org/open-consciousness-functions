// Read-only companion review of existing App assets. No runtime or publisher authority.
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

const APP = 'f8fcb0094df035f2cf549ede07af5b3a7fbcf86d';
const AFFIRMATION_AUDIO = 'ce595bfba06d16eb0e97ccfc4c93dfa56280d5fe';
const HISTORICAL_AUDIO = '3219583e2a97afa4fb512fe8765fc4770e24dedd';
const SITE_STAGE = '9f8b49b5f4956c7c29074784d00100f50dbc7719';
const LOCALES = ['es', 'pt-BR'];
const E = {
  affirmations: 'assets/practice/affirmations.json',
  morning: 'assets/practice/morning-cues.json',
  guides: 'assets/catalog/function-guides.json',
};
function require(test, reason) {
  if (!test) throw new Error(reason);
}
function sameIDs(a,b) {
  return new Set(a).size === a.length && new Set(b).size === b.length &&
    JSON.stringify([...a].sort()) === JSON.stringify([...b].sort());
}
function pointer(document, address) {
  require(typeof address === 'string' && /^\/(guides|chains)\//.test(address), 'Unexpected guide address');
  for (const component of address.slice(1).split('/')) {
    const key = component.replaceAll('~1','/').replaceAll('~0','~');
    require(document && typeof document === 'object' && Object.hasOwn(document,key), 'Missing guide address: '+address);
    document = document[key];
  }
  return document;
}
export function compareCompanions({english, historical, locales}) {
  const original = historical.originals.rows;
  const saved = english.morning.originals;
  require(historical.pack.status === 'provisional-reading-translation', 'Historical material must remain provisional');
  require(sameIDs(Object.keys(historical.pack.rows),original.map(r=>r.id)) &&
    sameIDs(saved.map(r=>r.command),original.map(r=>r.id)), 'Historical cue identity differs');
  const stored = new Map(saved.map(r=>[r.command,r]));
  for (const row of original) {
    const item = stored.get(row.id);
    require(item.title === row.title && item.text === row.text, 'Existing English historical cue changed');
    require(sameIDs(Object.keys(historical.pack.rows[row.id]),LOCALES), 'Historical reading locale differs');
  }
  const coverage = {};
  const ids = english.affirmations.lines.map(row=>row.id);
  require(sameIDs(Object.keys(locales),LOCALES), 'Expected exact companion locale set');
  for (const locale of LOCALES) {
    const {draft,supplement,preparation,transcript} = locales[locale];
    require(draft.locale === locale && draft.status === 'draft-not-enabled' &&
      sameIDs(Object.keys(draft.entries),ids), locale+': affirmation identity differs');
    require(Object.values(draft.entries).every(t=>typeof t === 'string' && t.trim()), 'Missing affirmation text');
    require(supplement.locale === locale && supplement.status === 'translation-draft' &&
      supplement.source_commit === english.guides.source, 'Guide supplement source differs');
    require(supplement.fields.length > 0 && new Set(supplement.fields.map(r=>r.address)).size === supplement.fields.length,
      'Missing or duplicate guide addresses');
    for (const row of supplement.fields) {
      require(pointer(english.guides,row.address) === row.source, 'Guide field source differs: '+row.address);
      require(typeof row.translation === 'string' && row.translation.trim(), 'Missing guide field translation');
    }
    require(preparation.locale === locale && preparation.status === 'provisional' &&
      preparation.recording_id === 'preparation-learning' && transcript.length &&
      preparation.transcript === transcript, 'Preparation staged transcript differs');
    coverage[locale] = {affirmations:ids.length,guideFields:supplement.fields.length,
      historicalReadings:original.length,preparationTranscriptExact:true};
  }
  return coverage;
}
function rejectChecks(input) {
  const negative = [
    [d=>delete d.locales.es.draft.entries[Object.keys(d.locales.es.draft.entries)[0]], 'affirmation identity differs'],
    [d=>d.locales.es.supplement.fields[0].source+='!', 'Guide field source differs'],
    [d=>d.english.morning.originals[0].text+='!', 'Existing English historical cue changed'],
    [d=>d.locales['pt-BR'].transcript+='!', 'Preparation staged transcript differs'],
  ];
  for (const [corrupt,expected] of negative) {
    const copy = structuredClone(input);
    corrupt(copy);
    let ownReason = false;
    try { compareCompanions(copy); } catch (error) { ownReason = error.message.includes(expected); }
    require(ownReason,'Corruption was not rejected at its expected boundary: '+expected);
  }
  return negative.length;
}
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
function git(repo,...args) {
  return execFileSync('git',['-C',repo,...args],{maxBuffer:8*1024*1024});
}
function blob(repo,ref,path) {
  return git(repo,'show',ref+':'+path);
}
function verifyGeneratedAffirmations(app, locale, source, draft, expected) {
  const work=mkdtempSync(join(tmpdir(),'ocf-review-companion-'));
  try {
    const inputs = {
      'pack_practice_affirmations_locale.cjs': blob(app,APP,'tool/pack_practice_affirmations_locale.cjs'),
      'practice_affirmation_preview_pin.json': blob(app,APP,'tool/practice_affirmation_preview_pin.json'),
      'source.js': source, 'english.json': blob(app,APP,E.affirmations), 'draft.json':draft,
    };
    for(const [path,bytes] of Object.entries(inputs)) writeFileSync(join(work,path),bytes,{flag:'wx'});
    execFileSync(process.execPath,['pack_practice_affirmations_locale.cjs','source.js','english.json',
      'draft.json',locale,'packed.json'],{cwd:work,maxBuffer:1024*1024});
    require(digest(readFileSync(join(work,'packed.json'))) === expected,'App affirmation asset differs: '+locale);
  } finally { rmSync(work,{recursive:true,force:true}); }
}
export function review(app,audio,site) {
  const parse = bytes => JSON.parse(bytes.toString('utf8'));
  const pins=parse(blob(app,APP,'packaging/regular-locale-pins.json'));
  require(pins.provenance.affirmations_audio === AFFIRMATION_AUDIO &&
    pins.provenance.historical_audio === HISTORICAL_AUDIO,'Unexpected App source registration');
  function appAsset(path,kind) {
    const bytes=blob(app,APP,path);
    require(pins[kind][path] === digest(bytes),'Unexpected App '+path);
    return parse(bytes);
  }
  const english=Object.fromEntries(Object.entries(E).map(([key,path])=>[key,appAsset(path,'english')]));
  const historicalSource=blob(audio,HISTORICAL_AUDIO,'scripts/morning_originals.json');
  const historicalBytes=blob(audio,HISTORICAL_AUDIO,'docs/localization/historical-human-plus-cues.json');
  const oldHistorical=blob(app,APP,'localization/historical-morning-cues.json');
  const historical = {originals:parse(historicalSource),pack:parse(historicalBytes)};
  require(historicalBytes.equals(oldHistorical) &&
    historical.pack.source.sha256 === digest(historicalSource) &&
    pins.localized['assets/practice/historical-morning-cues.json'] === digest(historicalBytes),
    'Historical provisional source or App packaging bytes changed');
  const locales = {};
  for (const locale of LOCALES) {
    const draftBytes=blob(audio,AFFIRMATION_AUDIO,'docs/localization/affirmations-drafts/'+locale+'.json');
    const draft=parse(draftBytes);
    const canonical='site/assets/js/affirmations-data.js';
    require(git(audio,'rev-parse',draft.sourceRevision+':'+canonical).toString().trim() === draft.sourceGitBlob &&
      digest(blob(audio,draft.sourceRevision,canonical)) === english.affirmations.sourceSha256,
      'Affirmation canonical English source differs');
    verifyGeneratedAffirmations(app,locale,blob(audio,draft.sourceRevision,canonical),draftBytes,
      pins.localized['assets/practice/affirmations-'+locale+'.json']);
    const supplement=appAsset('assets/catalog/function-locales-draft/guide-supplement-'+locale+'.json','localized');
    require(supplement.guide_sha256 === pins.english[E.guides],'Guide supplement English blob differs');
    const preparation=appAsset('assets/catalog/preparation-locales-draft/'+locale+'.json','localized');
    require(preparation.source_commit === pins.provenance.core,'Preparation Core pin differs');
    const transcript=blob(site,SITE_STAGE,locale.toLowerCase()+'/transcriptions/preparation-learning-'+locale+'.txt').toString('utf8');
    locales[locale]={draft,supplement,preparation,transcript};
  }
  return {schema:'ocf-app-companion-review/v1', appRevision:APP, affirmationAudio:AFFIRMATION_AUDIO,
    provisionalHistoricalAudio:HISTORICAL_AUDIO, websiteStage:SITE_STAGE, coverage:compareCompanions({english,historical,locales}),
    negativeCasesPassed:rejectChecks({english,historical,locales}),
    productionAuthorized:false, recordingReceiptVerified:false, authoredTimingVerified:false, generatedAffirmationAssetsVerified:true};
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  require(process.argv.length === 5,'Usage: node app_locale_companion_review.mjs APP_GIT AUDIO_GIT WEBSITE_STAGING_GIT');
  console.log(JSON.stringify(review(...process.argv.slice(2)),null,2));
}
