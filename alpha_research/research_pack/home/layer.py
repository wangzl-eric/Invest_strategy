"""One band and one style over a saved page, added as the home server sends it; the file is never changed (G272).

Why on the server: the saved pages were made by many builders over months, and a page that is built again can lose its
numbers or the lead's box. The band says what kind of page it is (``reports.KINDS``), gives the ways back (研究主页 and the
card) and a door to the card's other page. The style sets one font, one scale of headings, one text and link colour,
keeps a page from being wider than a phone, and puts it on a white sheet on the tinted desk of look B (the band stays
across the window). ``?raw=1`` gives the file as it is. Plan: ``docs/plans/2026-12-23_research_pages_redesign.md``,
sections 1 and 7.
"""

from __future__ import annotations

import html
import re
from typing import Sequence, Tuple

from alpha_research.research_pack.home import reports
from knowledge.shared import notation, page_look

_NAMED = re.compile(
    r"^(?P<day>\d{4}-\d\d-\d\d)_(?P<card>IDEA-\d{3,})_(?P<short>.+?)_(?:"
    + "|".join(k.zh for k in reports.KINDS.values())
    + r")(?:[._](?:zh|en))?\.html$"
)
_CARD = re.compile(r"idea[-_ ]?0*(\d{1,4})(?!\d)", re.I)
_DAY = re.compile(r"^\d{4}-\d\d-\d\d")
# the page is searched and put together as bytes: a page of several MB is then not turned into text and back
_TITLE = re.compile(rb"<title[^>]*>(.*?)</title>", re.S)
_VIEWPORT = re.compile(rb"name=[\"']viewport", re.I)
# a band the page already has stands first in its body, or after the line this layer puts there (a band quoted in a
# script or in the words of a page is not one)
_BEFORE_BAND = re.compile(rb"(<body[^>]*>|classList\.add\('rp'\)</script>)$")

# Pages the width rule of G294 would harm, by a part of their name, each with its reason. They keep their own width.
NOT_WIDE = {
    "研究页面重做_方案": "its pictures and samples stand side by side, measured for a column of 1144 px",
}

# Set on top of the page's own style. The prefix wins over plain element rules and leaves the page's classes alone. On a
# computer, text size and tables stay as the page has them, and the column fills the window (``page_look.wide_css``, G294; the
# script draws the charts again at their new width). No CSS variables
# here: old pages have their own --ink and --soft, and one box turned dark when this layer set --soft for itself. The phone
# rules are in place before the page draws its charts: a chart takes its phone form from window.innerWidth when it is drawn,
# and one thing wider than the screen makes that number large.
_NO_UPLOAD = (
    '<style>.modebar-btn[data-title^="Share chart"]{display:none!important}</style>'
)
_STYLE = """
html.rp{color-scheme:light;-webkit-text-size-adjust:100%}
html.rp body{font-family:%FONT%;-webkit-font-smoothing:antialiased}
html.rp body :is(h1,h2,h3,h4,p,li,td,th,summary,button,select,input,figcaption,dt,dd){font-family:inherit}
html.rp body h1{font-size:30px;line-height:1.35;font-weight:600;letter-spacing:-0.01em}
html.rp body h2{font-size:20px;line-height:1.45;font-weight:600;letter-spacing:-0.01em}
html.rp body h3{font-size:17px;line-height:1.5;font-weight:600}
html.rp body #zh-front h1{font-size:30px}
html.rp body #zh-front h2{font-size:20px}
html.rp .rp-scroll{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
html.rp body .rp-hint{margin:6px 0 2px;font-size:13px;line-height:1.5;color:#5f5f5f;text-align:left}
html.rp body table.rp-stick tr>:first-child{position:sticky;left:0;z-index:1;box-shadow:1px 0 0 #d9d9d9}
html.rp body table.rp-stick tr>.rp-white{background-color:#fff}
html.rp body td.rp-num{white-space:nowrap}
html.rp body :is(td,th).rp-words{text-align:left}
@media (min-width:%WIDE%px){
 /* a table of words is as wide as its words, a line of them no longer than one of the text */
 html.rp body table.rp-text{width:auto!important;max-width:100%}
 html.rp body table.rp-text :is(td,th){max-width:%LINE%}
 /* the words at the head of an item that also holds a table or a chart */
 html.rp body .rp-say{display:block;max-width:%LINE%}
 /* the right half of the window (G294): a box of words fills the column, long text stands in two columns, and the words
    under a small picture stand beside it. The script says which (function cols) */
 html.rp body .rp-box{max-width:none!important}
 html.rp body .rp-cols{columns:2;column-gap:40px;max-width:calc(2*%LINE% + 40px)!important}
 html.rp body .rp-cols :is(ul,ol,dl,li){max-width:none!important}
 html.rp body .rp-cols :is(p,blockquote){max-width:%LINE%!important}
 html.rp body .rp-cols>:first-child{margin-top:0}
 html.rp body .rp-cols>:last-child{margin-bottom:0}
 html.rp body .rp-cols>:is(p,blockquote),html.rp body .rp-cols li{break-inside:avoid}
 html.rp body .rp-cols.rp-loose>:is(p,blockquote),html.rp body .rp-cols.rp-loose li{break-inside:auto;orphans:2;widows:2}
 html.rp body .rp-side{display:grid;column-gap:32px;align-items:center}
 html.rp body .rp-in{margin:0}
 html.rp body :is(p,li,figcaption){text-wrap:pretty}
 /* QuantStats sheets: the charts in rows beside their column of numbers */
 html.rp body .container>#left{width:calc(100% - 370px);margin-right:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(600px,1fr));gap:0 18px;align-items:start}
}
@media (max-width:760px){
 /* room for the coloured edge; the page's own margin and padding stay, so its charts keep their width */
 html.rp body{border-left:6px solid transparent;overflow-wrap:break-word}
 html.rp body h1,html.rp body #zh-front h1{font-size:23px}
 html.rp body h2,html.rp body #zh-front h2{font-size:19px}
 html.rp body table{display:block;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}
 /* a short column was one character wide */
 html.rp body :is(td,th){min-width:3.2em}
 html.rp body td.rp-long{min-width:7em;white-space:normal}
 html.rp body tr>:first-child:not(.rp-num){white-space:normal!important;max-width:10em}
 html.rp body table.rp-stick tr>:first-child{min-width:5.5em}
 html.rp body table.rp-stick tr>.rp-long:first-child{min-width:8.5em}
 html.rp body .bc-table th{white-space:normal;vertical-align:bottom}
 html.rp body :is(img,video){max-width:100%;height:auto}
 html.rp body pre{white-space:pre-wrap;overflow-wrap:anywhere}
 html.rp body :is(p,li,h1,h2,h3,code,a){overflow-wrap:anywhere}
 html.rp mjx-container[display="true"],html.rp mjx-container.rp-wide{display:block;max-width:100%;overflow-x:auto;overflow-y:hidden}
 html.rp mjx-assistive-mml{max-width:100%}
 html.rp body :is(#left,#right){float:none;width:auto;max-width:100%;margin-left:0}
 html.rp body :is(#left,#right,.container,figure) svg:not(.main-svg){max-width:100%;height:auto}
}
"""
# The house colour of the words and links, and the ring round what the keyboard is on. A page with a dark look of its own
# gets them in light only: in the dark its own colours must stand (the dark house ink on its dark ground was unreadable).
_WORDS = (
    "html.rp body{color:%INK%}html.rp body a:not([class]){color:%LINK%}"
    "html.rp body :focus-visible{outline:3px solid %LINK%;outline-offset:2px}"
)
# Look B over a saved page (G272, DX202): the page is a white sheet on the tinted desk, under the band of its kind, which
# still runs across the whole window. Colours and corners are those of ``page_look.DESK``, written plainly (no variables,
# see above). Tables, notes and folds get their lines and grounds, never a verdict's green or red. Not for a page that
# draws a desk of its own, one left out of the width rule, or one with a dark look of its own: those keep theirs.
_DESK = """
html.rp{background:%GROUND%;padding:0 %M%px 20px}
html.rp>rp-band{display:block;margin:0 -%M%px %M%px}
:where(html.rp body){display:flow-root;background-color:%SHEET%}
html.rp body{margin-top:0!important;margin-bottom:0!important;border-radius:36px;padding:20px 24px 32px!important}
html.rp body>:is(main,.container,.wrap,.page,#zh-front){padding-left:0!important;padding-right:0!important}
html.rp body table :is(th,td),html.rp body #zh-front :is(th,td){border-color:%HAIR%}
html.rp body table :is(thead th,tr:first-child:has(>th+th)>th),html.rp body #zh-front th{color:%INK2%}
/* no fill where a head cell has no room at its left (rp-bare, set by the script): the words would sit on its edge */
html.rp body table:where(:not(.rp-bare)) :is(thead th,tr:first-child:has(>th+th)>th),
html.rp body #zh-front table:where(:not(.rp-bare)) th{background-color:%FILL%}
html.rp body #zh-front table.stack tr{border-color:%HAIR%;border-radius:12px}
html.rp body :is(h1,h2,hr){border-color:%HAIR%}
html.rp body :is(.note,.box,.toc,.verdict,.concl,.answer,.warn,.kind,.lead,pre){border-radius:12px}
/* a box with a bar down its left (rp-bar) keeps the bar straight */
html.rp body .rp-bar{border-top-left-radius:0;border-bottom-left-radius:0}
html.rp body #zh-front .answer{border-left:0;border-radius:12px;background:%SOFT%;padding:14px 18px}
html.rp body :is(.how,.means){color:%INK2%}
html.rp body :is(.how,.means) :is(b,strong){color:%INK%}
html.rp body summary:not(:is(td,th,li) summary){background-color:%SOFT%;color:%DARK%;border-radius:12px;padding:8px 12px}
@media (min-width:%WIDE%px){
 html.rp body{margin-left:auto!important;margin-right:auto!important;max-width:calc(%MOST%px + 2*%SIDE%)!important;
  padding-left:%SIDE%!important;padding-right:%SIDE%!important}
}
@media (max-width:760px){
 html.rp{padding:0 6px 12px}
 html.rp>rp-band{margin:0 -6px 10px}
 html.rp body{border-left:0;margin-left:0!important;margin-right:0!important;border-radius:24px;padding:16px 10px 24px!important}
 /* a box the page pulls out to the screen's edge (a header with a negative margin) stays inside the sheet */
 html.rp body>:is(header,section,div,aside,nav,footer){margin-left:0!important;margin-right:0!important}
 html.rp body>header{padding-left:10px;padding-right:10px}
}
"""
#: what stands for what in the three styles above
_SAID = {
    "%FONT%": page_look.FONT,
    "%WIDE%": str(page_look.WIDE_FROM),
    "%LINE%": page_look.LINE,
    "%INK%": page_look.INK,
    "%LINK%": page_look.LINK,
    "%GROUND%": page_look.DESK["--desk-ground"],
    "%SHEET%": page_look.DESK["--desk-sheet"],
    "%HAIR%": page_look.DESK["--desk-line"],
    "%FILL%": page_look.DESK["--desk-fill"],
    "%INK2%": page_look.DESK["--desk-ink2"],
    "%SOFT%": page_look.DESK["--desk-accent-soft"],
    "%DARK%": page_look.DESK["--desk-accent-dark"],
    "%MOST%": str(page_look.MOST),
    "%SIDE%": page_look.SIDE,
    "%M%": str(page_look.DESK_MARGIN),
}
# It takes the band out of the page's own column, and gives a table, picture or formula wider than the window a scroll of
# its own: when the page is there, when its formulas are set, when a fold opens and when the window changes. A table that
# scrolls says so in one line over it and keeps its first column in sight (G284: cut tables looked complete). A number
# never breaks over two lines, a column of words stands left, and a chart's box is as tall as its chart. On a phone the
# names of the curves go below the names of the holdings where the two legends lay over each other (nine older pages);
# the page's own buttons draw the chart again, so this is done after every drawing, twice at most.
_SCRIPT = """(function(){
var b=document.querySelector('rp-band'),t;
if(b&&b.parentNode===document.body)document.documentElement.insertBefore(b,document.body);
function fit(){var R=document.documentElement,W=R.clientWidth+1;
 /* on a desk, what is wider than the sheet's text scrolls inside the sheet, not out over the desk */
 if(parseFloat(getComputedStyle(R).paddingRight))W=Math.min(W,document.body.getBoundingClientRect().right-parseFloat(getComputedStyle(document.body).paddingRight)+1);
 document.querySelectorAll('body table,body svg,body pre,body mjx-container').forEach(function(e){
  var p=e.parentElement;
  if(!p||e.closest('.rp-scroll,.js-plotly-plot,.plotly-graph-div,rp-band'))return;
  if(e.localName!=='mjx-container'&&e.closest('mjx-container'))return;
  var o=getComputedStyle(p).overflowX;
  if(o==='auto'||o==='scroll'||e.getBoundingClientRect().right<=W)return;
  if(e.localName==='mjx-container'){e.classList.add('rp-wide');return}
  var d=document.createElement('div');d.className='rp-scroll';p.insertBefore(d,e);d.appendChild(e)});
 hint()}
var NUM=/^[\\s\\d.,:%+\\-\\u2212\\u2013\\u00b1\\u00d7~\\/()]*\\d[\\s\\d.,:%+\\-\\u2212\\u2013\\u00b1\\u00d7~\\/()]*$/;
function own(e){return !e.closest('.js-plotly-plot,.plotly-graph-div,rp-band,mjx-container')}
function cells(){document.querySelectorAll('body table').forEach(function(e){
 if(!own(e))return;var col=[];
 for(var r=0;r<e.rows.length;r++)for(var c=0,k=e.rows[r].cells;c<k.length;c++){
  var x=k[c],o=col[c]=col[c]||{all:[],n:0,w:0,l:0},s=x.textContent.trim();o.all.push(x);
  if(x.localName!=='td'||!s)continue;
  if(s.length<16&&NUM.test(s))x.classList.add('rp-num');
  if((s.match(/[\\u4e00-\\u9fffA-Za-z]/g)||[]).length>=Math.max(6,2*(s.match(/\\d/g)||[]).length)){o.l++;o.w++}
  else if(/^[+\\-\\u2212\\u00b1\\u00d7]|^\\d[\\d.,]*[.,%]|^[\\d\\s]*$/.test(s))o.n++;
  else if(/[\\u4e00-\\u9fffA-Za-z]{2}/.test(s))o.w++}
 if(!e.querySelector('[colspan],[rowspan]'))col.forEach(function(o){
  if(o.w&&!o.n)o.all.forEach(function(x){x.classList.add('rp-words');if(o.l)x.classList.add('rp-long')})})})}
function hint(){document.querySelectorAll('body table').forEach(function(e){
 if(!own(e))return;var s=e,h=null;
 while(s&&s!==document.body){var o=getComputedStyle(s).overflowX;if(o==='auto'||o==='scroll')break;s=s.parentElement}
 if(!s||s===document.body||!s.clientWidth)return;
 h=s.previousElementSibling;h=h&&h.classList.contains('rp-hint')?h:null;
 var wide=s.scrollWidth>s.clientWidth+2;
 if(!wide){if(h)h.hidden=true;e.classList.remove('rp-stick');return}
 if(h)h.hidden=false;else{h=document.createElement('div');h.className='rp-hint';h.setAttribute('aria-hidden','true');
  h.textContent='← 左右滑动看全表 →';s.parentNode.insertBefore(h,s)}
 var f=e.rows[e.rows.length-1];f=f&&f.cells[0];
 if(!f||e.querySelector('[rowspan],[colspan]')||f.offsetWidth>s.clientWidth*.45||e.classList.contains('rp-stick'))return;
 for(var r=0;r<e.rows.length;r++){var x=e.rows[r].cells[0];
  if(x&&/, 0\\)$|^transparent$/.test(getComputedStyle(x).backgroundColor))x.classList.add('rp-white')}
 e.classList.add('rp-stick')})}
function charts(){document.querySelectorAll('.js-plotly-plot').forEach(function(e){
 var g=e.querySelector('.main-svg'),h=g?g.getBoundingClientRect().height:0,p=e.parentElement;
 if(!h||(h<=e.clientHeight+2&&p.scrollHeight<=p.clientHeight+2))return;
 e.style.minHeight=h+'px';if(/px$/.test(p.style.height))p.style.height='auto'})}
function wide(){if(innerWidth<%WIDE%)return;var P=window.Plotly;
 document.querySelectorAll('.js-plotly-plot').forEach(function(e){
  var F=e._fullLayout,L=e.layout;if(!P||!F||!L||!e.offsetParent)return;
  if(/px/.test(e.style.width))e.style.width='100%';
  var w=e.clientWidth;if(w<300||Math.abs(F.width-w)<3||e.rpWide===w)return;e.rpWide=w;
  if(L.width)P.relayout(e,{width:null,autosize:true}).then(charts);else P.Plots.resize(e)});
 document.querySelectorAll('body img,body svg').forEach(function(e){
  if(!own(e)||e.parentElement.closest('svg')||e.rpSeen)return;var r=e.getBoundingClientRect(),n=e.naturalWidth||0;
  if(e.localName==='svg'){var a=e.getAttribute('width')||'',v=(e.getAttribute('viewBox')||'').split(/[\\s,]+/);
   n=/^[\\d.]+(px|pt)?$/.test(a)?parseFloat(a)*(/pt$/.test(a)?4/3:1):+v[2]||0}
  if(!n||!r.width)return;e.rpSeen=1;if(r.width>n*1.25+1)e.style.maxWidth=Math.round(n*1.25)+'px'});
 document.querySelectorAll('body li,body p').forEach(function(e){var b=/^(DIV|SECTION|TABLE|IMG|FIGURE|PRE|UL|OL|DETAILS|P|BR|H\\d)$/,s=0;
  if(!own(e)||e.rpSeen||e.clientWidth<=(e.closest('.rp-cols')?56:52)*parseFloat(getComputedStyle(e).fontSize))return;e.rpSeen=1;
  [].slice.call(e.childNodes).forEach(function(n){if(b.test(n.nodeName)){s=0;return}
   if(!s){s=document.createElement('span');s.className='rp-say';e.insertBefore(s,n)}s.appendChild(n)})});
 document.querySelectorAll('body table').forEach(function(e){if(!own(e)||e.rpSeen||!e.offsetParent)return;e.rpSeen=1;
  for(var i=0,k=e.querySelectorAll('td');i<k.length;i++){var x=k[i],f=parseFloat(getComputedStyle(x).fontSize);
   if(x.clientWidth>50*f&&x.textContent.trim().length>50&&!x.querySelector('table,img,svg,canvas,div')){e.classList.add('rp-text');return}}})}
var BUSY='div,section,table,img,canvas,figure,video,iframe,pre,details,input,select,button,script,svg:not(mjx-container svg)';
function px(v){return parseFloat(v)||0}
/* nothing a reader reads is under 13 px (G272): only what is smaller is lifted; charts, formulas, sub and sup stay */
function small(){var w=document.createTreeWalker(document.body,4),n,k=[];
 while((n=w.nextNode())){var e=n.parentElement;
  if(n.textContent.trim()&&!e.closest('svg,math,mjx-container,.MathJax,.katex,sub,sup,rp-band,script,style')&&px(getComputedStyle(e).fontSize)<12.95)k.push(e)}
 k.forEach(function(e){e.style.fontSize='13px'})}
/* for the two rules of the desk that a style cannot say: which box has a bar down its left, which table no head room */
function boxes(){document.querySelectorAll('body :is(.note,.box,.toc,.verdict,.concl,.answer,.warn,.kind,.lead,pre)').forEach(function(e){
 var s=getComputedStyle(e);if(px(s.borderLeftWidth)>1&&!px(s.borderTopWidth))e.classList.add('rp-bar')});
 document.querySelectorAll('body table').forEach(function(e){var h=e.querySelector('th');
  if(h&&px(getComputedStyle(h).paddingLeft)<4)e.classList.add('rp-bare')})}
function room(e){var s=getComputedStyle(e);return /^(block|flow-root|list-item)$/.test(s.display)&&s.columnCount==='auto'?
 e.clientWidth-px(s.paddingLeft)-px(s.paddingRight):0}
function prose(e){if(!/^(P|UL|OL|DL|BLOCKQUOTE)$/.test(e.nodeName)||!e.offsetHeight||e.querySelector(BUSY))return false;
 var s=getComputedStyle(e),x=e.textContent.trim(),b=e.firstElementChild;
 if(s.display!=='block'||s.float!=='none'||s.position!=='static'||s.columnCount!=='auto'||s.columnWidth!=='auto'||
  px(s.borderLeftWidth)||!/, 0\\)$|^transparent$/.test(s.backgroundColor))return false;
 if(/\\$\\$|\\\\\\[/.test(x)||e.querySelector('mjx-container[display]')||/(^|[\\s-])(cap|caption|title|toc|legend)/.test(e.className))return false;
 return !(e.localName==='p'&&e.offsetHeight<2*px(s.lineHeight)&&(/^(图|表|Fig|Table)/.test(x)||(b&&/^(B|STRONG)$/.test(b.nodeName)&&b.textContent.trim()===x)))}
function height(k){return k[k.length-1].getBoundingClientRect().bottom-k[0].getBoundingClientRect().top}
function wrap(k,c){var d=document.createElement('div');d.className=c;k[0].parentNode.insertBefore(d,k[0]);
 k.forEach(function(e){d.appendChild(e)});return d}
function columns(k){var h=height(k),l=px(getComputedStyle(k[0]).lineHeight)||24,a,z,d;
 k.forEach(function(e){e.rpCols=1});
 if(h<(k.length>1||k[0].localName!=='p'?4.5:7)*l||(k.length===1&&h>2200))return;
 a=getComputedStyle(k[0]).marginTop;z=getComputedStyle(k[k.length-1]).marginBottom;
 d=wrap(k,'rp-cols');d.style.marginTop=a;d.style.marginBottom=z;
 /* a few short paragraphs stay whole; only long text or a single block breaks inside */
 if((k.length===1||h>9*l)&&d.offsetHeight>.62*h)d.classList.add('rp-loose')}
function picture(e){var i=e.localName==='img'?e:e.querySelector('img');
 return i&&own(i)&&/^(P|FIGURE|IMG)$/.test(e.nodeName)&&e.querySelectorAll('img').length<2&&!(e.localName==='p'&&e.textContent.trim())?i:null}
function beside(s){if(!s||s.k.length<2)return;var w=s.i.offsetWidth,d=wrap(s.k.slice(1),'rp-by');d=wrap([s.k[0],d],'rp-side');
 d.style.gridTemplateColumns='minmax(0,'+w+'px) minmax(20em,1fr)'}
/* D: what a desk's two margins take from the column (0 without one). The two measures below count it back, so a page
   on the desk lays out its boxes and columns as it did before */
function cols(late){if(innerWidth<%WIDE%)return;var seen=new Set(),D=2*px(getComputedStyle(document.documentElement).paddingRight);
 document.querySelectorAll('body :is(div,section):not(:has(div,section,'+BUSY+')),body :is(div,section):has(>div[style*="font-weight:600;font-size:16px"])').forEach(function(e){
  if(e.rpBox||!own(e)||!e.offsetHeight||e.closest('.toc'))return;e.rpBox=1;var s=getComputedStyle(e),w=room(e.parentElement)+D;
  if(w<900||s.maxWidth==='none'||s.display!=='block'||s.float!=='none'||e.offsetWidth>.8*w)return;
  if(!px(s.borderLeftWidth)&&/, 0\\)$|^transparent$/.test(s.backgroundColor))return;
  if([].some.call(e.childNodes,function(n){return n.nodeType===3&&n.textContent.trim()})){
   if(e.querySelector('p,ul,ol,dl,blockquote'))return;
   var p=document.createElement('p');p.className='rp-in';while(e.firstChild)p.appendChild(e.firstChild);e.appendChild(p)}
  e.classList.add('rp-box')});
 document.querySelectorAll('body :is(p,ul,ol,dl,blockquote)').forEach(function(e){
  if(!e.rpCols&&own(e)&&e.offsetHeight&&!e.closest('li,td,th,nav,.toc,.rp-cols,.rp-side'))seen.add(e.parentElement)});
 seen.forEach(function(p){if(room(p)+D<900)return;var run=[],all=0,shot=null;
  function end(){if(run.length)columns(run);run=[];all=0}
  [].slice.call(p.childNodes).forEach(function(n){
   if(n.nodeType===8||(n.nodeType===3&&!n.textContent.trim()))return;
   var ok=n.nodeType===1&&!n.rpCols&&prose(n),i=n.nodeType===1&&picture(n);
   if(shot&&ok){var w=shot.i.offsetWidth,left=room(p)-w-32,f=px(getComputedStyle(n).fontSize);
    if(!late)return;
    if(w>300&&left>20*f&&(shot.h+=n.offsetHeight*n.offsetWidth/Math.min(left,48*f)+16)<shot.i.offsetHeight){shot.k.push(n);n.rpCols=1;return}}
   beside(shot);
   shot=i?{i:i,k:[n],h:0}:null;
   if(!ok){end();return}
   if(run.length&&all+n.offsetHeight>1500)end();run.push(n);all+=n.offsetHeight});
  beside(shot);
  end()})}
function names(e){var P=window.Plotly,F=e._fullLayout,a=e.querySelector('.infolayer .legend .bg'),b=e.querySelector('.infolayer .legend2 .bg');
 if(!P||!P.relayout||!e.on||!F||!F._size||!a||!b||innerWidth>760)return;
 if(!e.rpNames){e.rpNames=1;e.on('plotly_afterplot',function(){setTimeout(function(){names(e)},0)})}
 a=a.getBoundingClientRect();b=b.getBoundingClientRect();var o=b.bottom-a.top;
 if(!a.height||!b.height||a.top<b.top||o<=2){e.rpTries=0;return}
 e.rpTries=(e.rpTries||0)+1;if(e.rpTries>2)return;
 o=Math.ceil(o*1.2)+8;P.relayout(e,{height:F.height+o,'legend.y':F.legend.y-o/F._size.h}).then(charts)}
function legends(){document.querySelectorAll('.js-plotly-plot').forEach(names)}
document.addEventListener('DOMContentLoaded',function(){cols()});
addEventListener('load',function(){small();boxes();cells();wide();cols(1);fit();charts();legends();setTimeout(function(){small();wide();charts();legends()},1500);
 var m=window.MathJax;if(m&&m.startup&&m.startup.promise)m.startup.promise.then(fit)});
document.addEventListener('toggle',function(){small();wide();cols(1);fit();charts();legends()},true);
addEventListener('resize',function(){clearTimeout(t);t=setTimeout(function(){wide();cols(1);fit();charts();legends()},200)})})()""".replace(
    "%WIDE%", str(page_look.WIDE_FROM)
)


def no_upload(blob: bytes) -> bytes:
    """``blob`` without plotly's "Share chart..." button: one rule at the end of its head, or of the page if it has none.

    plotly 4 puts that button on every chart; it uploads the chart, data and all, to Plotly Cloud, and some saved pages
    hold licensed prices that may not leave this machine.
    """
    at = _find(blob, b"</head>")
    at = at if at >= 0 else len(blob)
    return _spliced(blob, [(at, at, _NO_UPLOAD)])


def about(rel: str) -> Tuple[str, str, str]:
    """(day, card, the card's short name) as the page's path says them; '' for what it does not say."""
    parts = rel.split("/")[::-1]  # the file's own name first, then its folders
    named = _NAMED.match(parts[0])
    if named:
        return named["day"], named["card"], named["short"]
    day = next((m[0] for m in map(_DAY.match, parts) if m), "")
    found = next((m for m in map(_CARD.search, parts) if m), None)
    return day, f"IDEA-{int(found[1]):03d}" if found else "", ""


def _find(blob: bytes, needle: bytes, start: int = 0) -> int:
    """Where ``needle`` first stands outside a script, or -1."""
    while True:
        at = blob.find(needle, start)
        script = blob.find(b"<script", start, max(at, start))
        if at < 0 or script < 0:
            return at
        end = blob.find(b"</script>", script)
        if end < 0:
            return -1
        start = end + len(b"</script>")


def _styled(blob: bytes, needle: bytes) -> bool:
    """Whether a style sheet of the page's own says ``needle``. A script's text is not one: the plotly library in most
    pages names a dark scheme in a sheet of its own.
    """
    at = _find(blob, b"<style")
    while at >= 0:
        end = blob.find(b"</style>", at)
        if end < 0:
            return False
        if blob.find(needle, at, end) >= 0:
            return True
        at = _find(blob, b"<style", end)
    return False


def _has_band(blob: bytes) -> bool:
    at = blob.find(b"<rp-band")
    while at >= 0:
        if _BEFORE_BAND.search(blob[max(0, at - 300) : at].rstrip()):
            return True
        at = blob.find(b"<rp-band", at + 1)
    return False


def _spliced(blob: bytes, changes: Sequence[Tuple[int, int, str]]) -> bytes:
    """``blob`` with each (start, end, words) put in over that stretch, made in one copy."""
    view, parts, last = memoryview(blob), [], 0
    for start, end, new in sorted(changes):
        parts += [view[last:start], new.encode("utf-8")]
        last = end
    return b"".join([*parts, view[last:]])


def dressed(
    blob: bytes,
    rel: str,
    kind: str,
    doors: Sequence[Tuple[str, str, str]] = (),
    note: str = "",
    find: str = "",
) -> bytes:
    """The page as the browser gets it. ``rel`` is its path in the reports folder or the repo, ``kind`` a key from
    :func:`reports.page_kind`, ``doors`` the card's other pages as (kind, kind name, address), ``note`` one more line of
    trusted HTML, ``find`` the server's search for a card (G272). A page that already carries a band, or is not UTF-8,
    goes out as it is.
    """
    try:
        blob.decode("utf-8")  # only to see that it is UTF-8
    except UnicodeDecodeError:
        return blob
    if _has_band(blob):
        return blob
    k = reports.KINDS.get(kind, reports.UNKNOWN)
    day, card, short = about(rel)
    head_end = _find(blob, b"</head>")
    at = _find(blob, b"<title")
    limit = (
        head_end if head_end >= 0 else _find(blob, b"<svg")
    )  # a drawing has titles too
    old = _TITLE.match(blob, at) if at >= 0 and (limit < 0 or at < limit) else None
    if old and 0 <= limit < old.end():
        old = None  # a title that does not end in its place is left alone
    said = html.unescape(old[1].decode("utf-8")).strip() if old else ""
    stem = _DAY.sub("", rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]).lstrip("_ ")
    if short:
        title = f"{k.zh} {short}（{card}）"
    elif k is reports.UNKNOWN or said.startswith(k.zh):
        title = said or stem
    else:
        title = f"{k.zh} {said or stem}"
    tag = f"<title>{html.escape(title)}</title>"
    head = f'<link rel="icon" href="{page_look.favicon(k.key)}">'
    if not _VIEWPORT.search(blob, 0, head_end if head_end >= 0 else len(blob)):
        head += '<meta name="viewport" content="width=device-width,initial-scale=1">'
    head += "" if old else tag
    own = any(part in rel for part in NOT_WIDE)
    dark = _styled(blob, b"prefers-color-scheme")  # a page with a dark look of its own
    desk = not (
        own or dark or _styled(blob, b"--desk-ground")
    )  # or one that draws its own desk
    style = _STYLE + ("" if own else page_look.wide_css("html.rp"))
    style += notation.PHONE_CSS.replace(".notation ", "html.rp body .notation ")
    style += f"@media (prefers-color-scheme:light){{{_WORDS}}}" if dark else _WORDS
    style += _DESK if desk else ""
    for name, value in _SAID.items():
        style = style.replace(name, value)
    head += f"<style>{style}</style>"
    line = f"{k.is_}；{k.isnt}。" if k.isnt else f"{k.is_}。"
    label = f"{card} {short}".strip()
    band = page_look.band(
        k.key, k.zh, line, card, label, day, doors, note, find, sheet=desk
    )
    mark = "document.documentElement.classList.add('rp')"
    script = _SCRIPT
    if own:
        script = script.replace(f"innerWidth<{page_look.WIDE_FROM}", "innerWidth<1e6")
    top = f"<script>{mark}</script>{band}<script>{script}</script>"
    body = _find(blob, b"<body", head_end) if head_end >= 0 else -1
    changes = [(old.start(), old.end(), tag)] if old else []
    if body >= 0:
        opened = blob.find(b">", body) + 1
        changes += [(head_end, head_end, head), (opened, opened, top)]
    else:  # a page without a head or a body of its own
        changes.append(
            (0, 0, f'<!doctype html><html lang="zh"><meta charset="utf-8">{head}{top}')
        )
    return _spliced(blob, changes)
