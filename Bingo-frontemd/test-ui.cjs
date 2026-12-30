// Node-only smoke tests. Render the actual React components without a browser.
const ts = require('typescript');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
for (const ext of ['.ts', '.tsx']) {
  require.extensions[ext] = (mod, file) => {
    const { outputText } = ts.transpileModule(fs.readFileSync(file,'utf8'), {
      fileName:file,
      compilerOptions:{module:ts.ModuleKind.CommonJS, target:ts.ScriptTarget.ES2022,
        jsx:ts.JsxEmit.ReactJSX, esModuleInterop:true}
    });
    mod._compile(outputText,file);
  };
}
function render(view, props) {
  const component = require('./src/components/'+view+'View.tsx').default;
  return renderToStaticMarkup(React.createElement(component,props));
}
const players = ['Alice','Bob'].map((name,i)=>({
  name,id:String(i),isConnected:true,isHost:!i,completedLines:[],bingoCount:0
}));
const grid = Array.from({length:5},(_,r)=>Array.from({length:5},(_,c)=>({
  value:5*r+c+1,isMarked:r===0
})));
const room = {players,code:'ABC234',hostId:'0',currentTurnPlayerId:'0',
  boards:{0:{grid}},selectedNumbers:[1,2,3,4,5]};
const props = {room,playerId:'0',busy:false};
assert.match(render('Login',{}), /Pick a nickname/);
assert.match(render('Home',{authUser:{isGuest:true},playerName:'Alice',roomCodeInput:''}),/Play computer/);
assert.match(render('Waiting',props),/btn-host-start/);
assert.doesNotMatch(render('Waiting',{...props,playerId:'1'}),/btn-host-start/);
room.players[0].completedLines=['ROW_0'];
room.players[0].bingoCount=1;
const board=render('Game',props);
assert.equal(board.match(/id="grid-cell-/g).length,25);
assert.equal(board.match(/id="grid-cell-[^"]+"[^>]*disabled/g).length,5);
assert.equal(board.match(/class="marked complete/g).length,5);
assert.equal(render('Game',{...props,busy:true}).match(/id="grid-cell-[^"]+"[^>]*disabled/g).length,25);
assert.match(board,/Your turn - tap a number/);
assert.match(board,/class="latest"/);
assert.match(board,/class="legend"/);
assert.match(render('Game',{...props,busy:true,pendingNumber:7}),/Calling 7/);
assert.match(render('Game',{...props,busy:true,reconnecting:true}),/Reconnecting/);
room.currentTurnPlayerId='1';
assert.equal(render('Game',props).match(/id="grid-cell-[^"]+"[^>]*disabled/g).length,25);
room.winnerIds=['0','1'];
assert.match(render('Winner',props),/You tied for first/);
assert.doesNotMatch(render('Winner',{...props,playerId:'1'}),/btn-host-replay/);
console.log('All five screens passed markup and game-state checks.');
