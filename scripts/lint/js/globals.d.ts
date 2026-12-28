// Names a page gets from outside its own scripts: the server's inline config and window.X exports.
declare var Trazo: any, Icons: any, PreviewModel: any, DiagramRenderer: any, DiagramEditor: any, DiagramComments: any;
declare var DiagramNotices: any, DiagramExport: any, DiagramLanding: any;
interface Window {
  [name: string]: any;
}
