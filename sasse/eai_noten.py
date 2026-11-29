# -*- coding: utf-8 -*-

import csv
from io import TextIOWrapper
import operator
from decimal import Decimal
from django.core.exceptions import ObjectDoesNotExist
from sasse.models import Teilnehmer
from sasse.models import Bewertung
from sasse.models import Bewertungsart
from sasse.forms import BewertungForm

def load_posten_from_csv(wettkampf, disziplin, posten, csvfile):
    # Für alle Posten gilt folgender CSV Aufbau:
    # BootNr,Ziel
    # 0001,9.5
    # 0002,10.0
    # Die weiteren Spalten sind von Posten abhängig
    # Felsen:
    #   BootNr,Ziel,Lappen,Abzugstellung,Abzuganprallen
    #   0001,9.5,false,2,1
    #   0002,10.0,true,0,0
    # Stange:
    #   BootNr,Ziel,Abzuganprallen
    #   0001,9.0,1
    #   0002,10.0,0
    # Landung bestimmtes Ziel
    #   BootNr,Ziel,DistanzZuWeit,Schraegstellung,Ruder,Anprallen
    #   0001,9.0,1,0,0,0
    #   0002,10.0,0,0,0,0
    # Landung höchstes Ziel
    #   BootNr,Ziel,DistanzZuWeit,Schraegstellung,Ruder,Anprallen,Hinaufrudern
    #   0001,9.0,1,0,0,0,2.0
    #   0002,10.0,0,0,0,0,0
    # Durchfahrt / Einfahren
    #   BootNr,Ziel,Anprallen,Anfassen,MarkierungImSchiff,Pfeiler
    #   0001,8.0,1,0,0,0
    #   0002,10.0,0,0,0,0
    # Antreten
    #   BootNr,Unsportlich,Tenue,FahrgeschirrFalsch,FahrgeschirrErsetzt
    #   0001,0,0,0,0,0
    #   0002,1,0,0,0,0
    
    #Postenart bestimmen, Spalten für Zielnote und Spalten für Silnote
    spaltenZiel = []
    spaltenStil = []
    if 'Felsen' in posten.postenart.name:
        spaltenZiel.append(1)
        spaltenStil.append(3)
        spaltenStil.append(4)
    elif 'Stange' in posten.postenart.name:
        spaltenZiel.append(1)
        spaltenStil.append(2)
    elif 'Durchfahrt' in posten.postenart.name or 'Einfahren' in posten.postenart.name:
        spaltenZiel.append(1)
        spaltenStil.append(2)
        spaltenStil.append(3)
        spaltenStil.append(4)
        spaltenStil.append(5)
    elif 'Landung' in posten.postenart.name and 'bestimmtes' in posten.postenart.name:
        spaltenZiel.append(1)
        spaltenStil.append(2)
        spaltenStil.append(3)
        spaltenStil.append(4)
        spaltenStil.append(5)
    elif 'Landung' in posten.postenart.name and 'höchstes' in posten.postenart.name:
        spaltenZiel.append(1)
        spaltenStil.append(2)
        spaltenStil.append(3)
        spaltenStil.append(4)
        spaltenStil.append(5)
        spaltenStil.append(6)
    elif 'Antreten' in posten.postenart.name:
        spaltenStil.append(1)
        spaltenStil.append(2)
        spaltenStil.append(3)
        spaltenStil.append(4)
    else:
        #Nicht so schön: Fehlermeldung pro Startnr. Wird hier etwas missbraucht...
        return (0, [[posten.postenart.name, 'Posten kann nicht importiert werden. Implementierung fehlt.']])

    noten = csv.reader(TextIOWrapper(csvfile), delimiter=',')
    ziel_art = None
    if len(spaltenZiel) > 0:
        ziel_art = Bewertungsart.objects.get(postenart=posten.postenart, gruppe='ZIEL', editierbar=True)
    stil_art = None
    if len(spaltenStil) > 0:
        stil_art = Bewertungsart.objects.get(postenart=posten.postenart, gruppe='STIL', editierbar=True)
    success = 0
    failed = {}

    for row in noten:
        if not row[0].strip().isdigit():
            continue
        startnr = int(row[0])
        try:
            teilnehmer = Teilnehmer.objects.get(disziplin=disziplin, startnummer=startnr)
        except Teilnehmer.DoesNotExist:
            failed[startnr] = "Startnummer nicht gefunden"
            continue

        ziel_note = 0.0
        for spalte in spaltenZiel:
            ziel_note = ziel_note + float(row[spalte].strip())
        stil_note = 0.0
        for spalte in spaltenStil:
            stil_note = stil_note + float(row[spalte].strip())

        failures = []
        for note, art in ((ziel_note, ziel_art), (stil_note, stil_art)):
            if not art is None:
                kwargs = {'posten': posten, 'bewertungsart': art,
                        'teilnehmer_id': teilnehmer.id}
                form = BewertungForm(data={'wert': note}, **kwargs)
                if not form.is_valid():
                    failures.append("{0}: Ungültiger Wert: {1}".format(art.name, note))
                    continue
                note = form.cleaned_data['wert']
                b, created = Bewertung.objects.get_or_create(defaults={'note': note}, **kwargs)
                if not created:
                    failures.append("{0} existiert schon ({1})".format(art.name, b))
        if failures:
            failed[startnr] = "; ".join(failures)
        else:
            success += 1
    failed_sorted = sorted(list(failed.items()), key=operator.itemgetter(0))
    return (success, failed_sorted)
