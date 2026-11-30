// Google Apps Script — email open tracker (Route A)
//
// SETUP:
// 1. Set SHEET_ID below to your Google Sheet's ID.
//    It's the part of the sheet URL between /d/ and /edit:
//    https://docs.google.com/spreadsheets/d/<<< THIS PART >>>/edit
// 2. Save (💾).
// 3. RE-DEPLOY so /exec runs the new code (keeps the same URL):
//    Deploy > Manage deployments > (pencil/Edit) > Version: "New version" > Deploy.
//
// The pixel URL from bulk_mailer.py is:  <WEB_APP_URL>/exec?id=<base64url(email)>

var SHEET_ID = '1oLAsulPlika1M1wKNpSK8eWYy6w80gXaeAOh0S9WXpA';

function doGet(e) {
  try {
    var id = (e && e.parameter && e.parameter.id) ? String(e.parameter.id) : '';
    var email = decodeId_(id);
    var ss = SpreadsheetApp.openById(SHEET_ID);   // explicit — works for standalone scripts too
    var sh = ss.getSheetByName('Opens');
    if (!sh) {
      sh = ss.insertSheet('Opens');
      sh.appendRow(['Opened At', 'Email', 'Raw ID']);
    }
    sh.appendRow([new Date(), email, id]);
  } catch (err) {
    console.error('tracker error: ' + err);  // shows up in Apps Script > Executions if something fails
  }
  // Apps Script can't return an image MIME type, but the recipient's mail client
  // still makes the request (which is what we log). An empty body is fine.
  return ContentService.createTextOutput('').setMimeType(ContentService.MimeType.TEXT);
}

function decodeId_(id) {
  if (!id) return '(unknown)';
  try {
    var b64 = id.replace(/-/g, '+').replace(/_/g, '/');
    while (b64.length % 4) b64 += '=';
    var bytes = Utilities.base64Decode(b64);
    return Utilities.newBlob(bytes).getDataAsString('UTF-8') || id;
  } catch (err) {
    return id; // fall back to the raw id if it isn't valid base64
  }
}
