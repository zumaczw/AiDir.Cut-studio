// Run inside Premiere with an open destination project. Never edits the original sequence.
(function(){
 var base=File($.fileName).parent, xml=File(base.fsName+"/sequence.xml"), sub=File(base.fsName+"/captions.srt");
 if(!app.project||!xml.exists)throw Error("Open the target project and check sequence.xml");
 var project=app.project, before={}, seqs=project.sequences, i;
 for(i=0;i<seqs.numSequences;i++)before[seqs[i].sequenceID]=true;
 var bin=project.rootItem.createBin("AiDir "+base.name);
 if(!project.importFiles([xml.fsName],true,bin,false))throw Error("Import failed");
 var seq=null;
 for(i=0;i<seqs.numSequences;i++){
  if(!before[seqs[i].sequenceID]){
   if(seq)throw Error("Multiple sequences imported. Check manually.");
   seq=seqs[i];
  }
 }
 if(!seq)throw Error("No new sequence detected. Inspect import report.");
 project.openSequence(seq.sequenceID);
 if(sub.exists){
  if(!project.importFiles([sub.fsName],true,bin,false))throw Error("Import captions.srt manually");
  var item=null;
  for(i=0;i<bin.children.numItems;i++)if(bin.children[i].name==="captions.srt")item=bin.children[i];
  if(!item||!seq.createCaptionTrack(item,0))throw Error("Attach captions.srt manually");
 }
 var rows=["AiDir22\t"+encodeURIComponent(seq.sequenceID)+"\t"+(sub.exists?"attached":"none")];
 function tracks(collection,prefix){
  for(var t=0;t<collection.numTracks;t++){
   var clips=collection[t].clips;
   for(var j=0;j<clips.numItems;j++){
    var c=clips[j],file=c.projectItem.getMediaPath();
    rows.push([prefix+(t+1),Math.round(30*c.start.seconds),Math.round(30*c.end.seconds),Math.round(30*c.inPoint.seconds),encodeURIComponent(file)].join("\t"));
   }
  }
 }
 tracks(seq.videoTracks,"V");tracks(seq.audioTracks,"A");
 var receipt=File(base.fsName+"/import-"+(new Date()).getTime()+".tsv");
 receipt.encoding="UTF-8";
 if(!receipt.open("w"))throw Error("Imported. Cannot write import receipt.");
 receipt.write(rows.join("\n"));receipt.close();
 return seq.name;
})();
