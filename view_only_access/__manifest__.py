{
    'name': "View Only Access",
    'version': '19.0.1.0.0',
    'summary': "A role that sees every app and every record, and changes nothing",
    'category': 'Hidden',
    'license': 'LGPL-3',
    'author': "Marwan Khater",
    'depends': ['base', 'web', 'mail'],
    'demo': ['demo/demo.xml'],
    'data': [
        'security/groups.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'view_only_access/static/src/view_only.js',
            'view_only_access/static/src/view_only.scss',
        ],
    },
    'installable': True,
}
