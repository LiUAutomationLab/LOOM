from pathlib import Path
from http.server import ThreadingHTTPServer
import socket
import unittest

from mt_collection_components import collection_callable
from mt_composites import method_class
from studio_configuration import edit_configuration
from studio_server import StudioHTTPServer,StudioHandler
from studio_source_editing import authored_workspace

LIBRARY=Path(__file__).resolve().parents[1]/'model_library'
MODEL='User Library/SimpleFuselage/FuselageStructure.mt'


class FuselageStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.workspace=authored_workspace(LIBRARY,MODEL)

    def test_nested_arc_and_thickening_dependencies_are_callable_and_execute(self):
        workspace=self.workspace;catalog=workspace['catalog']
        for name in ['SimpleFuselage.SimpleFuselage','Geometry.Curves.ArcCurve','Geometry.Solids.ThickenSurface']:
            with self.subTest(name=name):
                self.assertTrue(collection_callable(method_class(catalog,name),catalog))
        self.assertFalse(workspace['compilation_error'])
        self.assertFalse(workspace.get('evaluation_error'));self.assertEqual(workspace['warnings'],[])
        results=workspace['wireframe']['port_results']['make_output']
        self.assertEqual(len(results['frames']),15);self.assertEqual(len(results['stringers']),12)
        self.assertEqual(len(workspace['wireframe']['meshes']),28)
        for solid in [results['fuselage'],*results['frames'],*results['stringers']]:
            self.assertTrue(solid['valid']);self.assertTrue(solid['closed']);self.assertGreater(solid['volume'],0)
        self.assertFalse(results['fuselage']['visibility'])
        operations={call['operation'] for call in workspace['wireframe']['program_trace']}
        self.assertTrue({'arcCurve','thickenSurface'}<=operations)

    def test_parameter_changes_use_the_same_mt_structure(self):
        changed=edit_configuration(LIBRARY,{'source_path':MODEL,'source':self.workspace['source'],
                                            'parameter':'frameCount','expression':'5'})
        self.assertFalse(changed.get('evaluation_error'))
        results=changed['wireframe']['port_results']['make_output']
        self.assertEqual(len(results['frames']),5);self.assertEqual(len(results['stringers']),12)
        self.assertEqual(results['fuselage']['volume'],self.workspace['wireframe']['port_results']['make_output']['fuselage']['volume'])

    def test_only_one_backend_can_listen_on_a_port(self):
        with StudioHTTPServer(('127.0.0.1',0),StudioHandler) as first:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                self.assertEqual(first.socket.getsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE),1)
            for server in [StudioHTTPServer,ThreadingHTTPServer]:
                with self.subTest(server=server.__name__),self.assertRaises(OSError):
                    with server(first.server_address,StudioHandler):pass


if __name__=='__main__':unittest.main()
